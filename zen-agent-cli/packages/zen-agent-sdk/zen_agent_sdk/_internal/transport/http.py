"""HTTP transport for Zen Agent SDK.

This transport connects to a running zen-agent HTTP server and
communicates via REST API and Server-Sent Events (SSE).
"""

import asyncio
import json
import logging
from collections.abc import AsyncIterable, AsyncIterator
from typing import Any

import httpx

from . import Transport
from ...types import ZenAgentOptions

logger = logging.getLogger(__name__)


class HTTPTransport(Transport):
    """Transport that connects to zen-agent HTTP server.
    
    This transport uses REST API for commands and SSE for streaming
    responses, providing an alternative to subprocess communication.
    """

    def __init__(
        self,
        base_url: str,
        prompt: str | AsyncIterable[dict[str, Any]],
        options: ZenAgentOptions,
        timeout: float = 300.0,
    ):
        """Initialize HTTP transport.
        
        Args:
            base_url: Base URL of the zen-agent server
            prompt: Initial prompt string or async iterable of messages
            options: Agent options
            timeout: Request timeout in seconds
        """
        self.base_url = base_url.rstrip("/")
        self.prompt = prompt
        self.options = options
        self.timeout = timeout
        
        self._client: httpx.AsyncClient | None = None
        self._session_id: str | None = None
        self._message_queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._connected = False
        self._closed = False

    async def connect(self) -> None:
        """Connect to the HTTP server and create a session."""
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=self.timeout,
        )
        
        # Verify server is available
        try:
            response = await self._client.get("/health")
            response.raise_for_status()
        except httpx.HTTPError as e:
            raise ConnectionError(f"Failed to connect to server: {e}") from e
        
        # Create or resume session
        if self.options.resume:
            self._session_id = self.options.resume
            # Verify session exists
            try:
                response = await self._client.get(f"/session/{self._session_id}")
                response.raise_for_status()
            except httpx.HTTPStatusError as e:
                if e.response.status_code == 404:
                    raise ValueError(f"Session not found: {self._session_id}") from e
                raise
        else:
            # Create new session
            response = await self._client.post("/session/", json={})
            response.raise_for_status()
            data = response.json()
            self._session_id = data["id"]
        
        self._connected = True
        logger.debug(f"Connected to server, session: {self._session_id}")

    async def write(self, data: str) -> None:
        """Send a message to the server.
        
        For HTTP transport, this sends a prompt request and starts
        streaming the response.
        """
        if not self._client or not self._session_id:
            raise RuntimeError("Transport not connected")
        
        if self._closed:
            raise RuntimeError("Transport is closed")
        
        try:
            message = json.loads(data.strip())
        except json.JSONDecodeError:
            # Treat as raw prompt text
            message = {"type": "user", "message": {"role": "user", "content": data.strip()}}
        
        # Handle different message types
        msg_type = message.get("type")
        
        if msg_type == "control_request":
            # Handle control requests
            await self._handle_control_request(message)
        elif msg_type == "user" or "message" in message:
            # Send prompt and stream response
            prompt_text = message.get("message", {}).get("content", "")
            if not prompt_text and isinstance(message.get("content"), str):
                prompt_text = message["content"]
            
            asyncio.create_task(self._stream_prompt(prompt_text))
        else:
            logger.warning(f"Unknown message type: {msg_type}")

    async def _handle_control_request(self, request: dict[str, Any]) -> None:
        """Handle a control request."""
        request_id = request.get("request_id")
        req_data = request.get("request", {})
        subtype = req_data.get("subtype")
        
        try:
            if subtype == "interrupt":
                # Abort current execution
                await self._client.post(f"/session/{self._session_id}/abort")
                response = {"subtype": "success", "request_id": request_id, "response": {}}
            elif subtype == "initialize":
                # Return server capabilities
                response = {
                    "subtype": "success",
                    "request_id": request_id,
                    "response": {"capabilities": ["streaming", "tools", "hooks"]},
                }
            else:
                response = {
                    "subtype": "error",
                    "request_id": request_id,
                    "error": f"Unsupported control request: {subtype}",
                }
        except Exception as e:
            response = {
                "subtype": "error",
                "request_id": request_id,
                "error": str(e),
            }
        
        # Queue the control response
        await self._message_queue.put({
            "type": "control_response",
            "response": response,
        })

    async def _stream_prompt(self, prompt: str) -> None:
        """Send prompt and stream response via SSE."""
        if not self._client or not self._session_id:
            return
        
        try:
            async with self._client.stream(
                "POST",
                f"/session/{self._session_id}/prompt",
                json={"text": prompt},
            ) as response:
                response.raise_for_status()
                
                event_type = "text"
                async for line in response.aiter_lines():
                    if self._closed:
                        break
                    
                    if not line:
                        continue
                    
                    if line.startswith("event:"):
                        event_type = line[6:].strip()
                    elif line.startswith("data:"):
                        data_str = line[5:].strip()
                        try:
                            data = json.loads(data_str)
                        except json.JSONDecodeError:
                            data = {"content": data_str}
                        
                        # Convert SSE event to SDK message format
                        message = self._convert_sse_to_message(event_type, data)
                        await self._message_queue.put(message)
                        
        except Exception as e:
            logger.error(f"Error streaming prompt: {e}")
            await self._message_queue.put({
                "type": "error",
                "error": str(e),
            })

    def _convert_sse_to_message(self, event_type: str, data: dict[str, Any]) -> dict[str, Any]:
        """Convert SSE event to SDK message format."""
        if event_type == "text":
            return {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": data.get("content", "")}],
                },
            }
        elif event_type == "tool_start":
            return {
                "type": "assistant",
                "message": {
                    "role": "assistant",
                    "content": [{
                        "type": "tool_use",
                        "id": data.get("tool_id", ""),
                        "name": data.get("tool_name", ""),
                        "input": data.get("tool_input", {}),
                    }],
                },
            }
        elif event_type == "tool_end":
            return {
                "type": "tool_result",
                "tool_use_id": data.get("tool_id", ""),
                "content": data.get("tool_result", ""),
            }
        elif event_type == "done":
            return {
                "type": "result",
                "subtype": "success",
                "session_id": self._session_id,
                "is_error": False,
                "duration_ms": data.get("duration_ms", 0),
                "num_turns": data.get("num_turns", 1),
            }
        elif event_type == "error":
            return {
                "type": "result",
                "subtype": "error",
                "session_id": self._session_id,
                "is_error": True,
                "error": data.get("error", "Unknown error"),
            }
        else:
            return {"type": event_type, **data}

    async def read_messages(self) -> AsyncIterator[dict[str, Any]]:
        """Read messages from the queue."""
        while not self._closed:
            try:
                message = await asyncio.wait_for(
                    self._message_queue.get(),
                    timeout=1.0,
                )
                yield message
                
                # Check for end conditions
                if message.get("type") == "result":
                    break
                if message.get("type") == "error":
                    break
                    
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                break

    async def close(self) -> None:
        """Close the HTTP client."""
        self._closed = True
        if self._client:
            await self._client.aclose()
            self._client = None

    def is_ready(self) -> bool:
        """Check if connected to server."""
        return self._connected and not self._closed

    async def end_input(self) -> None:
        """Signal end of input (no-op for HTTP transport)."""
        pass


__all__ = ["HTTPTransport"]
