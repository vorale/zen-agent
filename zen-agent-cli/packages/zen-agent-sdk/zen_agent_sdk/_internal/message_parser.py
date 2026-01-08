"""Message parser for converting raw messages to SDK types."""

from typing import Any

from ..types import (
    AssistantMessage,
    ContentBlock,
    Message,
    ResultMessage,
    StreamEvent,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
)


def parse_content_block(block: dict[str, Any]) -> ContentBlock:
    """Parse a content block from raw data."""
    block_type = block.get("type")
    
    if block_type == "text":
        return TextBlock(text=block.get("text", ""))
    elif block_type == "tool_use":
        return ToolUseBlock(
            id=block.get("id", ""),
            name=block.get("name", ""),
            input=block.get("input", {}),
        )
    elif block_type == "tool_result":
        return ToolResultBlock(
            tool_use_id=block.get("tool_use_id", ""),
            content=block.get("content"),
            is_error=block.get("is_error"),
        )
    else:
        # Default to text block
        return TextBlock(text=str(block))


def parse_message(data: dict[str, Any]) -> Message:
    """Parse a raw message dictionary into a typed Message object.
    
    Args:
        data: Raw message dictionary from transport
        
    Returns:
        Typed Message object (UserMessage, AssistantMessage, etc.)
    """
    msg_type = data.get("type")
    
    if msg_type == "user":
        message_data = data.get("message", {})
        content = message_data.get("content", "")
        
        # Handle content as string or list of blocks
        if isinstance(content, list):
            parsed_content = [parse_content_block(b) for b in content]
        else:
            parsed_content = str(content)
        
        return UserMessage(
            content=parsed_content,
            uuid=data.get("uuid"),
            parent_tool_use_id=data.get("parent_tool_use_id"),
        )
    
    elif msg_type == "assistant":
        message_data = data.get("message", {})
        content = message_data.get("content", [])
        
        # Parse content blocks
        if isinstance(content, list):
            parsed_content = [parse_content_block(b) for b in content]
        elif isinstance(content, str):
            parsed_content = [TextBlock(text=content)]
        else:
            parsed_content = []
        
        return AssistantMessage(
            content=parsed_content,
            model=message_data.get("model", data.get("model", "unknown")),
            parent_tool_use_id=data.get("parent_tool_use_id"),
        )
    
    elif msg_type == "system":
        return SystemMessage(
            subtype=data.get("subtype", ""),
            data=data.get("data", {}),
        )
    
    elif msg_type == "result":
        return ResultMessage(
            subtype=data.get("subtype", ""),
            duration_ms=data.get("duration_ms", 0),
            is_error=data.get("is_error", False),
            num_turns=data.get("num_turns", 0),
            session_id=data.get("session_id", ""),
            total_cost_usd=data.get("total_cost_usd"),
            usage=data.get("usage"),
            result=data.get("result"),
        )
    
    elif msg_type == "stream_event":
        return StreamEvent(
            uuid=data.get("uuid", ""),
            session_id=data.get("session_id", ""),
            event=data.get("event", {}),
            parent_tool_use_id=data.get("parent_tool_use_id"),
        )
    
    else:
        # Unknown type - wrap as system message
        return SystemMessage(
            subtype=msg_type or "unknown",
            data=data,
        )


__all__ = ["parse_message", "parse_content_block"]
