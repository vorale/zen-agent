"""Global events SSE endpoint for zen-agent server.

This module provides the SSE endpoint for subscribing to global events
such as session status changes and tool executions.

Requirements:
- 10.1: SSE connection via GET /events
- 10.2: Session status change events
- 10.3: Tool execution events
- 10.4: Event structure with type, timestamp, payload
"""

import asyncio
import json
from datetime import datetime
from typing import AsyncGenerator, Any
from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from src.server.models import EventResponse

router = APIRouter()


class EventBroadcaster:
    """Manages event broadcasting to connected SSE clients."""
    
    def __init__(self):
        self._subscribers: list[asyncio.Queue] = []
        self._lock = asyncio.Lock()
    
    async def subscribe(self) -> asyncio.Queue:
        """Subscribe to events.
        
        Returns:
            Queue that will receive events.
        """
        queue: asyncio.Queue = asyncio.Queue()
        async with self._lock:
            self._subscribers.append(queue)
        return queue
    
    async def unsubscribe(self, queue: asyncio.Queue):
        """Unsubscribe from events.
        
        Args:
            queue: The queue to remove.
        """
        async with self._lock:
            if queue in self._subscribers:
                self._subscribers.remove(queue)
    
    async def broadcast(self, event: EventResponse):
        """Broadcast an event to all subscribers.
        
        Args:
            event: The event to broadcast.
        """
        async with self._lock:
            for queue in self._subscribers:
                try:
                    await queue.put(event)
                except Exception:
                    pass
    
    @property
    def subscriber_count(self) -> int:
        """Get the number of active subscribers."""
        return len(self._subscribers)


# Global broadcaster instance
_broadcaster: EventBroadcaster | None = None


def get_broadcaster() -> EventBroadcaster:
    """Get or create the global event broadcaster."""
    global _broadcaster
    if _broadcaster is None:
        _broadcaster = EventBroadcaster()
    return _broadcaster


async def emit_event(
    event_type: str,
    payload: dict[str, Any],
    session_id: str | None = None,
):
    """Emit a global event to all connected clients.
    
    Args:
        event_type: Type of the event (e.g., "session_created", "tool_executed").
        payload: Event-specific data.
        session_id: Optional session ID related to the event.
    """
    broadcaster = get_broadcaster()
    event = EventResponse(
        type=event_type,
        timestamp=datetime.now(),
        session_id=session_id,
        payload=payload,
    )
    await broadcaster.broadcast(event)


async def _event_generator(
    request: Request,
    queue: asyncio.Queue,
) -> AsyncGenerator[dict, None]:
    """Generate SSE events from the queue.
    
    Args:
        request: The FastAPI request object.
        queue: The event queue to read from.
    
    Yields:
        SSE event dictionaries.
    """
    broadcaster = get_broadcaster()
    
    try:
        # Send initial connection event
        yield {
            "event": "connected",
            "data": json.dumps({
                "message": "Connected to event stream",
                "timestamp": datetime.now().isoformat(),
            })
        }
        
        while True:
            # Check if client disconnected
            if await request.is_disconnected():
                break
            
            try:
                # Wait for event with timeout to allow disconnect checks
                event = await asyncio.wait_for(queue.get(), timeout=30.0)
                
                yield {
                    "event": event.type,
                    "data": json.dumps({
                        "type": event.type,
                        "timestamp": event.timestamp.isoformat(),
                        "session_id": event.session_id,
                        "payload": event.payload,
                    })
                }
            except asyncio.TimeoutError:
                # Send keepalive ping
                yield {
                    "event": "ping",
                    "data": json.dumps({
                        "timestamp": datetime.now().isoformat(),
                    })
                }
    finally:
        await broadcaster.unsubscribe(queue)


@router.get("/events")
async def subscribe_events(request: Request) -> EventSourceResponse:
    """Subscribe to global events via SSE.
    
    Establishes an SSE connection that receives events for:
    - Session status changes (created, deleted, etc.)
    - Tool executions
    - Agent activity
    
    Args:
        request: The FastAPI request object.
    
    Returns:
        EventSourceResponse streaming events.
    """
    broadcaster = get_broadcaster()
    queue = await broadcaster.subscribe()
    
    return EventSourceResponse(
        _event_generator(request, queue),
        media_type="text/event-stream",
    )


@router.get("/events/status")
async def get_events_status() -> dict:
    """Get the status of the event broadcasting system.
    
    Returns:
        Dictionary with subscriber count and status.
    """
    broadcaster = get_broadcaster()
    return {
        "subscribers": broadcaster.subscriber_count,
        "status": "active",
    }
