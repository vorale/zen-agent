"""Type definitions for the Zen Agent SDK.

This module defines the types used by the SDK, following the pattern
established by claude-agent-sdk-python.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, field_validator


# Permission modes
PermissionMode = Literal["default", "acceptEdits", "bypassPermissions"]


# =============================================================================
# Content Block Types
# =============================================================================

@dataclass
class TextBlock:
    """Text content block."""
    text: str


@dataclass
class ToolUseBlock:
    """Tool use content block."""
    id: str
    name: str
    input: dict[str, Any]


@dataclass
class ToolResultBlock:
    """Tool result content block."""
    tool_use_id: str
    content: str | list[dict[str, Any]] | None = None
    is_error: bool | None = None


ContentBlock = TextBlock | ToolUseBlock | ToolResultBlock


# =============================================================================
# Message Types
# =============================================================================

@dataclass
class UserMessage:
    """User message."""
    content: str | list[ContentBlock]
    uuid: str | None = None
    parent_tool_use_id: str | None = None


@dataclass
class AssistantMessage:
    """Assistant message with content blocks."""
    content: list[ContentBlock]
    model: str
    parent_tool_use_id: str | None = None


@dataclass
class SystemMessage:
    """System message with metadata."""
    subtype: str
    data: dict[str, Any]


@dataclass
class ResultMessage:
    """Result message with cost and usage information."""
    subtype: str
    duration_ms: int
    is_error: bool
    num_turns: int
    session_id: str
    total_cost_usd: float | None = None
    usage: dict[str, Any] | None = None
    result: str | None = None


@dataclass
class StreamEvent:
    """Stream event for partial message updates during streaming."""
    uuid: str
    session_id: str
    event: dict[str, Any]
    parent_tool_use_id: str | None = None


Message = UserMessage | AssistantMessage | SystemMessage | ResultMessage | StreamEvent


# =============================================================================
# Tool Permission Types
# =============================================================================

@dataclass
class ToolPermissionContext:
    """Context information for tool permission callbacks."""
    signal: Any | None = None


@dataclass
class PermissionResultAllow:
    """Allow permission result."""
    behavior: Literal["allow"] = "allow"
    updated_input: dict[str, Any] | None = None


@dataclass
class PermissionResultDeny:
    """Deny permission result."""
    behavior: Literal["deny"] = "deny"
    message: str = ""
    interrupt: bool = False


PermissionResult = PermissionResultAllow | PermissionResultDeny

CanUseTool = Callable[
    [str, dict[str, Any], ToolPermissionContext],
    Awaitable[PermissionResult],
]


# =============================================================================
# Hook Types
# =============================================================================

HookEvent = Literal[
    "PreToolUse",
    "PostToolUse",
    "UserPromptSubmit",
    "Stop",
]


class BaseHookInput(BaseModel):
    """Base hook input fields."""
    session_id: str
    cwd: str
    permission_mode: str | None = None


class PreToolUseHookInput(BaseHookInput):
    """Input data for PreToolUse hook events."""
    hook_event_name: Literal["PreToolUse"] = "PreToolUse"
    tool_name: str
    tool_input: dict[str, Any]


class PostToolUseHookInput(BaseHookInput):
    """Input data for PostToolUse hook events."""
    hook_event_name: Literal["PostToolUse"] = "PostToolUse"
    tool_name: str
    tool_input: dict[str, Any]
    tool_response: Any


class UserPromptSubmitHookInput(BaseHookInput):
    """Input data for UserPromptSubmit hook events."""
    hook_event_name: Literal["UserPromptSubmit"] = "UserPromptSubmit"
    prompt: str


class StopHookInput(BaseHookInput):
    """Input data for Stop hook events."""
    hook_event_name: Literal["Stop"] = "Stop"
    stop_hook_active: bool


HookInput = PreToolUseHookInput | PostToolUseHookInput | UserPromptSubmitHookInput | StopHookInput


class HookContext(BaseModel):
    """Context information for hook callbacks."""
    signal: Any | None = None


HookCallback = Callable[
    [HookInput, str | None, HookContext],
    Awaitable[dict[str, Any]],
]


@dataclass
class HookMatcher:
    """Hook matcher configuration."""
    matcher: str | None = None
    hooks: list[HookCallback] = field(default_factory=list)
    timeout: float | None = None


# =============================================================================
# Agent Options
# =============================================================================

@dataclass
class ZenAgentOptions:
    """Options for Zen Agent SDK queries."""
    
    # Tools configuration
    allowed_tools: list[str] = field(default_factory=list)
    disallowed_tools: list[str] = field(default_factory=list)
    
    # System prompt
    system_prompt: str | None = None
    
    # Permission mode
    permission_mode: PermissionMode | None = None
    
    # Session management
    continue_conversation: bool = False
    resume: str | None = None
    
    # Limits
    max_turns: int | None = None
    
    # Model configuration
    model: str | None = None
    
    # Working directory
    cwd: str | Path | None = None
    
    # Server configuration (for subprocess transport)
    server_path: str | Path | None = None
    
    # Environment variables
    env: dict[str, str] = field(default_factory=dict)
    
    # Tool permission callback
    can_use_tool: CanUseTool | None = None
    
    # Hook configurations
    hooks: dict[HookEvent, list[HookMatcher]] | None = None
    
    # Streaming options
    include_partial_messages: bool = False


# =============================================================================
# Pydantic Models for API Responses (backward compatibility)
# =============================================================================

class Session(BaseModel):
    """A conversation session."""
    id: str
    title: str | None = None
    created_at: datetime
    updated_at: datetime
    message_count: int


class MessageResponse(BaseModel):
    """A message in a conversation session."""
    id: str
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    tokens: dict[str, int] | None = None
    tool_calls: list[dict[str, Any]] | None = None


class StreamChunk(BaseModel):
    """A chunk from the SSE stream."""
    type: Literal["text", "tool_start", "tool_end", "done", "error"]
    content: str | None = None
    tool_name: str | None = None
    tool_input: dict[str, Any] | None = None
    tool_result: str | None = None
    error: str | None = None


class FileContent(BaseModel):
    """File content response."""
    path: str
    content: str
    size: int
    lines: int | None = None


class DirectoryEntry(BaseModel):
    """A directory entry."""
    name: str
    path: str
    is_directory: bool
    size: int | None = None
    modified_at: datetime | None = None


class Subagent(BaseModel):
    """A subagent definition."""
    name: str
    role: str
    status: Literal["idle", "running", "completed"]
    tools: list[str]


class Config(BaseModel):
    """Configuration response."""
    model: dict[str, Any]
    tools: dict[str, Any]
    context: dict[str, Any]
    session: dict[str, Any]


class Event(BaseModel):
    """A global event."""
    type: str
    timestamp: datetime | str
    session_id: str | None = None
    payload: dict[str, Any]
    
    @field_validator("timestamp", mode="before")
    @classmethod
    def parse_timestamp(cls, v):
        """Parse timestamp from string if needed."""
        if isinstance(v, str):
            return datetime.fromisoformat(v.replace("Z", "+00:00"))
        return v


# =============================================================================
# Control Protocol Types
# =============================================================================

class ControlRequest(BaseModel):
    """Control request from SDK to server."""
    type: Literal["control_request"] = "control_request"
    request_id: str
    request: dict[str, Any]


class ControlResponse(BaseModel):
    """Control response from server to SDK."""
    type: Literal["control_response"] = "control_response"
    response: dict[str, Any]
