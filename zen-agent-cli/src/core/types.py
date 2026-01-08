"""Core type definitions for zen-agent-cli.

This module defines the Pydantic models used throughout the application
for sessions, messages, and related data structures.

Requirements:
- 4.2: Message SHALL include role (user or assistant), content, and timestamp
- 4.3: Assistant messages SHALL include token usage information
- 4.4: Messages with tool calls SHALL include tool name and result
"""

from datetime import datetime
from enum import Enum
from typing import Any, Literal
from pydantic import BaseModel, Field
import uuid


class SessionStatus(str, Enum):
    """Status of a session."""
    IDLE = "idle"
    RUNNING = "running"
    COMPLETED = "completed"
    ERROR = "error"


class ToolCall(BaseModel):
    """A tool call made by the assistant.
    
    Attributes:
        id: Unique identifier for the tool call.
        name: Name of the tool that was called.
        input: Input parameters passed to the tool.
        result: Result returned by the tool.
        error: Error message if the tool call failed.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    input: dict[str, Any] = Field(default_factory=dict)
    result: str | None = None
    error: str | None = None


class TokenUsage(BaseModel):
    """Token usage information for a message.
    
    Attributes:
        input_tokens: Number of input tokens.
        output_tokens: Number of output tokens.
        total_tokens: Total number of tokens.
    """
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class Message(BaseModel):
    """A message in a conversation session.
    
    Attributes:
        id: Unique identifier for the message.
        session_id: ID of the session this message belongs to.
        role: Role of the message sender ('user' or 'assistant').
        content: The message content.
        created_at: Timestamp when the message was created.
        tokens: Token usage information (for assistant messages).
        tool_calls: List of tool calls made in this message.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime = Field(default_factory=datetime.now)
    tokens: dict[str, int] | None = None
    tool_calls: list[dict[str, Any]] | None = None
    
    model_config = {"extra": "allow"}


class Session(BaseModel):
    """A conversation session.
    
    Attributes:
        id: Unique identifier for the session.
        title: Optional title for the session.
        created_at: Timestamp when the session was created.
        updated_at: Timestamp when the session was last updated.
        status: Current status of the session.
        messages: List of messages in the session.
    """
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    title: str | None = None
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    status: SessionStatus = SessionStatus.IDLE
    messages: list[Message] = Field(default_factory=list)
    
    model_config = {"extra": "allow"}
    
    @property
    def message_count(self) -> int:
        """Return the number of messages in the session."""
        return len(self.messages)


class StreamChunkType(str, Enum):
    """Type of streaming chunk."""
    TEXT = "text"
    TOOL_START = "tool_start"
    TOOL_END = "tool_end"
    DONE = "done"
    ERROR = "error"


class StreamChunk(BaseModel):
    """A chunk of streaming response.
    
    Attributes:
        type: Type of the chunk (text, tool_start, tool_end, done, error).
        content: Text content (for text chunks).
        tool_name: Name of the tool (for tool chunks).
        tool_input: Input to the tool (for tool_start chunks).
        tool_result: Result from the tool (for tool_end chunks).
        error: Error message (for error chunks).
    """
    type: StreamChunkType
    content: str | None = None
    tool_name: str | None = None
    tool_input: dict[str, Any] | None = None
    tool_result: str | None = None
    error: str | None = None


class AgentEvent(BaseModel):
    """An event from the agent system.
    
    Attributes:
        type: Type of the event.
        timestamp: When the event occurred.
        session_id: ID of the related session (if any).
        payload: Event-specific data.
    """
    type: str
    timestamp: datetime = Field(default_factory=datetime.now)
    session_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
