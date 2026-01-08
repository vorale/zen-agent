"""Prompt processing routes for zen-agent server.

This module provides REST API endpoints for sending prompts to the agent
and retrieving messages from sessions.

Requirements:
- 3.1: POST /session/{id}/prompt processes prompts through the agent
- 3.2: Streaming response using SSE
- 3.3: Text events emitted during generation
- 3.4: Tool events emitted during tool calls
- 3.5: Done event emitted on completion
- 3.6: Error events emitted on failure
- 3.7: POST /session/{id}/abort stops execution
- 4.1: GET /session/{id}/messages returns all messages
"""

import asyncio
import json
import logging
from typing import AsyncGenerator

from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse

from src.core.session_manager import (
    SessionManager,
    SessionNotFoundError as CoreSessionNotFoundError,
)
from src.core.types import SessionStatus
from src.core.agent_factory import AgentFactory
from src.core.config_loader import load_config, get_default_config, merge_config
from src.core.jsonl_session_writer import JsonlSessionWriter
from src.server.errors import SessionNotFoundError
from src.server.models import (
    PromptRequest,
    AbortResponse,
    MessageResponse,
    MessageListResponse,
    ToolCallResponse,
)

# Setup logging
logger = logging.getLogger(__name__)

router = APIRouter()

# Store active agents per session
_active_agents: dict[str, any] = {}
_agent_factories: dict[str, AgentFactory] = {}
_jsonl_writers: dict[str, JsonlSessionWriter] = {}


def get_session_manager(request: Request) -> SessionManager:
    """Get the session manager from app state."""
    if not hasattr(request.app.state, 'session_manager'):
        workspace_dir = request.app.state.workspace_dir
        sessions_dir = workspace_dir / ".sessions"
        request.app.state.session_manager = SessionManager(sessions_dir)
    return request.app.state.session_manager


async def get_or_create_agent(session_id: str, request: Request, manager: SessionManager):
    """Get existing agent for session or create a new one.
    
    If the agent doesn't exist but the session has previous messages,
    those messages are loaded into the agent's context for continuity.
    """
    if session_id in _active_agents:
        return _active_agents[session_id]
    
    workspace_dir = request.app.state.workspace_dir
    
    # Load config
    try:
        config = load_config()
    except Exception:
        config = get_default_config()
    
    # Merge with any app-level config
    if hasattr(request.app.state, 'config') and request.app.state.config:
        config = merge_config(config, request.app.state.config)
    
    # Create agent factory
    factory = AgentFactory(config, workspace_dir, session_id)
    _agent_factories[session_id] = factory
    
    # Create agent with callback_handler=None to disable stdout printing
    # This is important for server mode where we stream via SSE
    agent = await factory.create_agent(callback_handler=None)
    
    # Load previous messages from session into agent context for continuity
    try:
        previous_messages = manager.get_messages(session_id)
        if previous_messages:
            logger.info("Loading %d previous messages into agent context", len(previous_messages))
            for msg in previous_messages:
                # Convert SessionManager message format to Strands agent format
                agent.messages.append({
                    "role": msg.role,
                    "content": [{"text": msg.content}] if msg.content else []
                })
    except Exception as e:
        logger.warning("Could not load previous messages: %s", e)
    
    _active_agents[session_id] = agent
    
    logger.info("Created new agent for session %s", session_id)
    return agent


def cleanup_agent(session_id: str):
    """Clean up agent resources for a session."""
    if session_id in _active_agents:
        del _active_agents[session_id]
    if session_id in _agent_factories:
        del _agent_factories[session_id]
    if session_id in _jsonl_writers:
        del _jsonl_writers[session_id]


def get_or_create_jsonl_writer(
    session_id: str,
    workspace_dir: str,
) -> JsonlSessionWriter:
    """Get existing JSONL writer for session or create a new one."""
    if session_id not in _jsonl_writers:
        _jsonl_writers[session_id] = JsonlSessionWriter(
            str(workspace_dir),
            session_id,
        )
    return _jsonl_writers[session_id]


async def stream_agent_response(
    session_id: str,
    prompt: str,
    manager: SessionManager,
    request: Request,
) -> AsyncGenerator[dict, None]:
    """Stream agent response as SSE events using Strands stream_async.

    Uses Strands Agent's stream_async() for real-time streaming of:
    - Text content (data events)
    - Tool use (current_tool_use events)
    - Tool results (message events)
    - Subagent status updates (subagent_status events)
    
    Also writes session data to ~/.zen/projects/ for claudecodeui history.
    """
    logger.info("[STREAM] Starting stream for session %s", session_id)
    
    # Queue for receiving subagent status updates
    status_queue: asyncio.Queue = asyncio.Queue()
    
    def on_subagent_status(event: dict):
        """Callback for subagent status changes - puts event in queue."""
        try:
            status_queue.put_nowait(event)
        except asyncio.QueueFull:
            pass
    
    # Register callback for subagent status updates
    try:
        from src.hooks.async_subagent_hook import get_deferred_manager
        deferred_manager = get_deferred_manager()
        deferred_manager.add_status_callback(session_id, on_subagent_status)
    except ImportError:
        deferred_manager = None

    try:
        manager.add_message(session_id, "user", prompt)
        manager.update_session(session_id, status=SessionStatus.RUNNING)

        agent = await get_or_create_agent(session_id, request, manager)
        
        # Get JSONL writer for claudecodeui history
        workspace_dir = request.app.state.workspace_dir
        jsonl_writer = get_or_create_jsonl_writer(session_id, workspace_dir)
        
        # Write user message to JSONL
        jsonl_writer.write_user_message(prompt)

        input_tokens = 0
        output_tokens = 0
        full_response = ""
        tool_calls = []
        current_tool = None
        tool_results = {}

        logger.info("[STREAM] Starting stream_async...")

        async for event in agent.stream_async(prompt):
            # Text streaming - emit immediately for real-time display
            if "data" in event:
                text_chunk = event["data"]
                full_response += text_chunk
                yield {
                    "event": "text",
                    "data": json.dumps({"content": text_chunk})
                }

            # Tool use start - emit tool_use event for claudecodeui
            if "current_tool_use" in event:
                tool_info = event["current_tool_use"]
                tool_name = tool_info.get("name")
                tool_id = tool_info.get("toolUseId")

                if tool_name and tool_id and tool_id != (current_tool or {}).get("id"):
                    current_tool = {
                        "id": tool_id,
                        "name": tool_name,
                        "input": tool_info.get("input", {})
                    }
                    tool_calls.append(current_tool)

                    # Emit tool_use in claudecodeui expected format
                    yield {
                        "event": "tool_use",
                        "data": json.dumps({
                            "content": [{
                                "type": "tool_use",
                                "name": tool_name,
                                "input": tool_info.get("input", {}),
                                "id": tool_id
                            }]
                        })
                    }
                    logger.info("[STREAM] Tool use: %s (%s)", tool_name, tool_id)

            # Message events contain tool results
            if "message" in event:
                msg = event["message"]
                if isinstance(msg, dict) and msg.get("role") == "user":
                    content = msg.get("content", [])
                    for block in content:
                        if isinstance(block, dict) and block.get("toolResult"):
                            tool_result = block["toolResult"]
                            tool_use_id = block.get("toolUseId", "")
                            result_content = tool_result.get("content", [])

                            # Extract text from result content
                            result_text = ""
                            for item in result_content:
                                if isinstance(item, dict) and "text" in item:
                                    result_text += item["text"]

                            tool_results[tool_use_id] = result_text

                            # Emit tool_result in claudecodeui expected format
                            yield {
                                "event": "tool_result",
                                "data": json.dumps({
                                    "role": "user",
                                    "content": [{
                                        "type": "tool_result",
                                        "tool_use_id": tool_use_id,
                                        "content": result_text,
                                        "is_error": tool_result.get("status") == "error"
                                    }]
                                })
                            }
                            logger.info("[STREAM] Tool result for %s", tool_use_id)

            # Final result with metrics
            if "result" in event:
                result = event["result"]
                if hasattr(result, "metrics") and result.metrics:
                    metrics = result.metrics
                    if hasattr(metrics, "accumulated_usage"):
                        usage = metrics.accumulated_usage or {}
                        input_tokens = usage.get("inputTokens", 0)
                        output_tokens = usage.get("outputTokens", 0)
            
            # Drain subagent status queue and emit events
            while not status_queue.empty():
                try:
                    status_event = status_queue.get_nowait()
                    yield {
                        "event": "subagent_status",
                        "data": json.dumps(status_event)
                    }
                except asyncio.QueueEmpty:
                    break

        logger.info("[STREAM] Stream complete: %d chars", len(full_response))

        # Save to session
        tokens = {"input_tokens": input_tokens, "output_tokens": output_tokens}
        manager.add_message(
            session_id,
            "assistant",
            full_response,
            tokens=tokens,
            tool_calls=tool_calls if tool_calls else None
        )
        manager.update_session(session_id, status=SessionStatus.IDLE)

        # Write assistant message to JSONL for claudecodeui history
        tool_use_blocks = []
        for tc in tool_calls:
            tool_use_blocks.append({
                "type": "tool_use",
                "id": tc.get("id", ""),
                "name": tc.get("name", ""),
                "input": tc.get("input", {})
            })
        jsonl_writer.write_assistant_message(
            full_response,
            tokens=tokens,
            tool_use=tool_use_blocks if tool_use_blocks else None
        )

        # Write summary based on first user message
        summary = prompt[:50] + "..." if len(prompt) > 50 else prompt
        jsonl_writer.write_summary(summary)

        yield {
            "event": "done",
            "data": json.dumps({"status": "completed", "tokens": tokens})
        }

    except Exception as e:
        logger.error("[STREAM] Error: %s", e, exc_info=True)
        try:
            manager.update_session(session_id, status=SessionStatus.ERROR)
        except Exception:
            pass
        yield {
            "event": "error",
            "data": json.dumps({"error": str(e)})
        }
    finally:
        # Clean up subagent status callback
        if deferred_manager:
            deferred_manager.remove_status_callback(session_id)


@router.post("/{session_id}/prompt")
async def send_prompt(
    request: Request,
    session_id: str,
    body: PromptRequest,
) -> EventSourceResponse:
    """Send a prompt and stream the response.
    
    Args:
        request: The FastAPI request object.
        session_id: The ID of the session.
        body: The prompt request body.
    
    Returns:
        SSE stream of response events.
    
    Raises:
        HTTPException: 404 if session not found.
    """
    logger.info("[PROMPT] Received request for session %s", session_id)
    logger.info("[PROMPT] Request body.text: %s", body.text)
    
    manager = get_session_manager(request)
    
    try:
        manager.get_session(session_id)
    except CoreSessionNotFoundError as exc:
        logger.error("[PROMPT] Session not found: %s", session_id)
        raise SessionNotFoundError(session_id) from exc
    
    logger.info("[PROMPT] Starting EventSourceResponse stream")
    return EventSourceResponse(
        stream_agent_response(session_id, body.text, manager, request)
    )


@router.post("/{session_id}/abort", response_model=AbortResponse)
async def abort_session(request: Request, session_id: str) -> AbortResponse:
    """Abort the current agent execution.
    
    Args:
        request: The FastAPI request object.
        session_id: The ID of the session.
    
    Returns:
        Success response.
    
    Raises:
        HTTPException: 404 if session not found.
    """
    manager = get_session_manager(request)
    
    try:
        session = manager.get_session(session_id)
    except CoreSessionNotFoundError as exc:
        raise SessionNotFoundError(session_id) from exc
    
    # Update session status to idle (abort)
    if session.status == SessionStatus.RUNNING:
        manager.update_session(session_id, status=SessionStatus.IDLE)
        # Clean up agent
        cleanup_agent(session_id)
        return AbortResponse(success=True, message="Execution aborted")
    
    return AbortResponse(success=True, message="No execution to abort")


@router.get("/{session_id}/messages", response_model=MessageListResponse)
async def get_messages(request: Request, session_id: str) -> MessageListResponse:
    """Get all messages in a session.
    
    Args:
        request: The FastAPI request object.
        session_id: The ID of the session.
    
    Returns:
        List of messages in the session.
    
    Raises:
        HTTPException: 404 if session not found.
    """
    manager = get_session_manager(request)
    
    try:
        messages = manager.get_messages(session_id)
    except CoreSessionNotFoundError as exc:
        raise SessionNotFoundError(session_id) from exc
    
    message_responses = []
    for msg in messages:
        tool_calls = None
        if msg.tool_calls:
            tool_calls = [
                ToolCallResponse(
                    id=tc.get("id", ""),
                    name=tc.get("name", ""),
                    input=tc.get("input", {}),
                    result=tc.get("result"),
                    error=tc.get("error"),
                )
                for tc in msg.tool_calls
            ]
        
        message_responses.append(
            MessageResponse(
                id=msg.id,
                session_id=msg.session_id,
                role=msg.role,
                content=msg.content,
                created_at=msg.created_at,
                tokens=msg.tokens,
                tool_calls=tool_calls,
            )
        )
    
    return MessageListResponse(
        messages=message_responses,
        total=len(message_responses),
    )
