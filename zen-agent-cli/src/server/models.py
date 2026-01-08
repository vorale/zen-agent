"""Server request/response models for zen-agent API.

This module defines Pydantic models for all API endpoints including
session management, prompt processing, file operations, subagent
operations, and configuration.

Requirements:
- 2.1: Session creation via POST /session
- 3.1: Prompt processing via POST /session/{id}/prompt
- 4.1: Message retrieval via GET /session/{id}/messages
- 5.1, 5.2: File read and list operations
- 6.1: Subagent listing and execution
- 7.1: Configuration retrieval and update
"""

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


# =============================================================================
# Session Models (Requirements 2.1, 2.2, 2.3, 2.4, 2.5, 2.6)
# =============================================================================

class SessionCreateRequest(BaseModel):
    """Request model for creating a new session.
    
    Attributes:
        title: Optional title for the session.
    """
    title: str | None = None


class SessionResponse(BaseModel):
    """Response model for session data.
    
    Attributes:
        id: Unique identifier for the session.
        title: Optional title for the session.
        created_at: Timestamp when the session was created.
        updated_at: Timestamp when the session was last updated.
        message_count: Number of messages in the session.
    """
    id: str
    title: str | None
    created_at: datetime
    updated_at: datetime
    message_count: int


class SessionListResponse(BaseModel):
    """Response model for listing sessions.
    
    Attributes:
        sessions: List of session summaries.
        total: Total number of sessions.
    """
    sessions: list[SessionResponse]
    total: int


class SessionDeleteResponse(BaseModel):
    """Response model for session deletion.
    
    Attributes:
        success: Whether the deletion was successful.
        message: Descriptive message about the operation.
    """
    success: bool
    message: str


# =============================================================================
# Prompt Models (Requirements 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.7)
# =============================================================================

class PromptRequest(BaseModel):
    """Request model for sending a prompt.
    
    Attributes:
        text: The prompt text to send to the agent.
        attachments: Optional list of file paths to attach.
    """
    text: str
    attachments: list[str] | None = None


class StreamChunkResponse(BaseModel):
    """Response model for a streaming chunk.
    
    Attributes:
        type: Type of the chunk (text, tool_start, tool_end, done, error).
        content: Text content (for text chunks).
        tool_name: Name of the tool (for tool chunks).
        tool_input: Input to the tool (for tool_start chunks).
        tool_result: Result from the tool (for tool_end chunks).
        error: Error message (for error chunks).
    """
    type: Literal["text", "tool_start", "tool_end", "done", "error"]
    content: str | None = None
    tool_name: str | None = None
    tool_input: dict[str, Any] | None = None
    tool_result: str | None = None
    error: str | None = None


class AbortResponse(BaseModel):
    """Response model for aborting a session.
    
    Attributes:
        success: Whether the abort was successful.
        message: Descriptive message about the operation.
    """
    success: bool
    message: str


# =============================================================================
# Message Models (Requirements 4.1, 4.2, 4.3, 4.4)
# =============================================================================

class ToolCallResponse(BaseModel):
    """Response model for a tool call.
    
    Attributes:
        id: Unique identifier for the tool call.
        name: Name of the tool that was called.
        input: Input parameters passed to the tool.
        result: Result returned by the tool.
        error: Error message if the tool call failed.
    """
    id: str
    name: str
    input: dict[str, Any] = Field(default_factory=dict)
    result: str | None = None
    error: str | None = None


class MessageResponse(BaseModel):
    """Response model for a message.
    
    Attributes:
        id: Unique identifier for the message.
        session_id: ID of the session this message belongs to.
        role: Role of the message sender ('user' or 'assistant').
        content: The message content.
        created_at: Timestamp when the message was created.
        tokens: Token usage information (for assistant messages).
        tool_calls: List of tool calls made in this message.
    """
    id: str
    session_id: str
    role: Literal["user", "assistant"]
    content: str
    created_at: datetime
    tokens: dict[str, int] | None = None
    tool_calls: list[ToolCallResponse] | None = None


class MessageListResponse(BaseModel):
    """Response model for listing messages.
    
    Attributes:
        messages: List of messages in the session.
        total: Total number of messages.
    """
    messages: list[MessageResponse]
    total: int


# =============================================================================
# File Models (Requirements 5.1, 5.2, 5.3, 5.4)
# =============================================================================

class FileReadRequest(BaseModel):
    """Request model for reading a file.
    
    Attributes:
        path: Path to the file relative to workspace.
        offset: Starting line offset (0-based).
        limit: Maximum number of lines to read.
    """
    path: str
    offset: int = 0
    limit: int = 2000


class FileReadResponse(BaseModel):
    """Response model for file content.
    
    Attributes:
        path: Path to the file.
        content: File content.
        size: File size in bytes.
        lines: Total number of lines in the file.
    """
    path: str
    content: str
    size: int
    lines: int


class FileInfo(BaseModel):
    """Information about a file or directory.
    
    Attributes:
        name: Name of the file or directory.
        path: Full path relative to workspace.
        is_directory: Whether this is a directory.
        size: File size in bytes (0 for directories).
        modified_at: Last modification timestamp.
    """
    name: str
    path: str
    is_directory: bool
    size: int = 0
    modified_at: datetime | None = None


class FileListRequest(BaseModel):
    """Request model for listing directory contents.
    
    Attributes:
        path: Path to the directory relative to workspace.
        recursive: Whether to list recursively.
    """
    path: str = "."
    recursive: bool = False


class FileListResponse(BaseModel):
    """Response model for directory listing.
    
    Attributes:
        path: Path to the directory.
        files: List of files and directories.
        total: Total number of items.
    """
    path: str
    files: list[FileInfo]
    total: int


# =============================================================================
# Subagent Models (Requirements 6.1, 6.2, 6.3, 6.4)
# =============================================================================

class SubagentResponse(BaseModel):
    """Response model for subagent information.
    
    Attributes:
        name: Name of the subagent.
        role: Role/description of the subagent.
        status: Current status of the subagent.
        tools: List of tools available to the subagent.
    """
    name: str
    role: str
    status: Literal["idle", "running", "completed"] = "idle"
    tools: list[str] = Field(default_factory=list)


class SubagentListResponse(BaseModel):
    """Response model for listing subagents.
    
    Attributes:
        subagents: List of subagent information.
        total: Total number of subagents.
    """
    subagents: list[SubagentResponse]
    total: int


class SubagentRunRequest(BaseModel):
    """Request model for running a subagent.
    
    Attributes:
        prompt: The prompt to send to the subagent.
    """
    prompt: str


class SubagentRunResponse(BaseModel):
    """Response model for subagent execution result.
    
    Attributes:
        name: Name of the subagent that was run.
        result: Result from the subagent execution.
        success: Whether the execution was successful.
        error: Error message if execution failed.
    """
    name: str
    result: str | None = None
    success: bool = True
    error: str | None = None


class AsyncTaskStatus(BaseModel):
    """Status of an async subagent task.
    
    Attributes:
        task_id: Unique identifier for the async task.
        agent_id: Name of the subagent executing the task.
        task: The task/prompt being executed.
        status: Current status (running, completed, error).
        started_at: Unix timestamp when task started.
        elapsed_seconds: Seconds since task started.
        error: Error message if task failed.
    """
    task_id: str
    agent_id: str
    task: str
    status: Literal["running", "completed", "error"]
    started_at: float
    elapsed_seconds: float
    error: str | None = None


class AsyncTaskSummary(BaseModel):
    """Summary counts of async tasks.
    
    Attributes:
        running: Number of currently running tasks.
        completed: Number of completed tasks.
        failed: Number of failed tasks.
    """
    running: int = 0
    completed: int = 0
    failed: int = 0


class AsyncTaskListResponse(BaseModel):
    """Response model for listing async subagent tasks.
    
    Attributes:
        tasks: List of async task statuses.
        summary: Summary counts by status.
    """
    tasks: list[AsyncTaskStatus]
    summary: AsyncTaskSummary


# =============================================================================
# Configuration Models (Requirements 7.1, 7.2, 7.3)
# =============================================================================

class ModelConfig(BaseModel):
    """Model configuration.
    
    Attributes:
        provider: Model provider name.
        model_id: Model identifier.
        temperature: Sampling temperature.
        max_tokens: Maximum tokens to generate.
    """
    provider: str | None = None
    model_id: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None


class ToolsConfig(BaseModel):
    """Tools configuration.
    
    Attributes:
        enabled: List of enabled tool names.
        disabled: List of disabled tool names.
    """
    enabled: list[str] | None = None
    disabled: list[str] | None = None


class ContextConfig(BaseModel):
    """Context configuration.
    
    Attributes:
        max_history: Maximum number of messages to include in context.
        include_system_prompt: Whether to include system prompt.
    """
    max_history: int | None = None
    include_system_prompt: bool | None = None


class SessionConfig(BaseModel):
    """Session configuration.
    
    Attributes:
        auto_save: Whether to auto-save sessions.
        storage_dir: Directory for session storage.
    """
    auto_save: bool | None = None
    storage_dir: str | None = None


class ConfigResponse(BaseModel):
    """Response model for configuration.
    
    Attributes:
        model: Model configuration.
        tools: Tools configuration.
        context: Context configuration.
        session: Session configuration.
    """
    model: dict[str, Any] = Field(default_factory=dict)
    tools: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    session: dict[str, Any] = Field(default_factory=dict)


class ConfigUpdateRequest(BaseModel):
    """Request model for updating configuration.
    
    Attributes:
        model: Partial model configuration to update.
        tools: Partial tools configuration to update.
        context: Partial context configuration to update.
    """
    model: dict[str, Any] | None = None
    tools: dict[str, Any] | None = None
    context: dict[str, Any] | None = None


class ConfigUpdateResponse(BaseModel):
    """Response model for configuration update.
    
    Attributes:
        success: Whether the update was successful.
        config: Updated configuration.
        message: Descriptive message about the operation.
    """
    success: bool
    config: ConfigResponse
    message: str


# =============================================================================
# Event Models (Requirements 10.1, 10.2, 10.3, 10.4)
# =============================================================================

class EventResponse(BaseModel):
    """Response model for a global event.
    
    Attributes:
        type: Type of the event.
        timestamp: When the event occurred.
        session_id: ID of the related session (if any).
        payload: Event-specific data.
    """
    type: str
    timestamp: datetime
    session_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


# =============================================================================
# Error Models
# =============================================================================

class ErrorResponse(BaseModel):
    """Response model for errors.
    
    Attributes:
        error: Error type or code.
        message: Human-readable error message.
        details: Additional error details.
    """
    error: str
    message: str
    details: dict[str, Any] | None = None
