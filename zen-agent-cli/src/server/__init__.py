"""HTTP server module for zen-agent-cli.

This package contains the FastAPI-based HTTP server that exposes
zen-agent-cli functionality via REST API and SSE.
"""

from .app import create_app
from .errors import (
    SessionNotFoundError,
    FileNotFoundError,
    DirectoryNotFoundError,
    FileAccessDeniedError,
    InvalidConfigError,
    SubagentNotFoundError,
    InvalidPathError,
    PromptProcessingError,
)
from .models import (
    # Session models
    SessionCreateRequest,
    SessionResponse,
    SessionListResponse,
    SessionDeleteResponse,
    # Prompt models
    PromptRequest,
    StreamChunkResponse,
    AbortResponse,
    # Message models
    ToolCallResponse,
    MessageResponse,
    MessageListResponse,
    # File models
    FileReadRequest,
    FileReadResponse,
    FileInfo,
    FileListRequest,
    FileListResponse,
    # Subagent models
    SubagentResponse,
    SubagentListResponse,
    SubagentRunRequest,
    SubagentRunResponse,
    # Config models
    ModelConfig,
    ToolsConfig,
    ContextConfig,
    SessionConfig,
    ConfigResponse,
    ConfigUpdateRequest,
    ConfigUpdateResponse,
    # Event models
    EventResponse,
    # Error models
    ErrorResponse,
)

__all__ = [
    "create_app",
    # Error exceptions
    "SessionNotFoundError",
    "FileNotFoundError",
    "DirectoryNotFoundError",
    "FileAccessDeniedError",
    "InvalidConfigError",
    "SubagentNotFoundError",
    "InvalidPathError",
    "PromptProcessingError",
    # Session models
    "SessionCreateRequest",
    "SessionResponse",
    "SessionListResponse",
    "SessionDeleteResponse",
    # Prompt models
    "PromptRequest",
    "StreamChunkResponse",
    "AbortResponse",
    # Message models
    "ToolCallResponse",
    "MessageResponse",
    "MessageListResponse",
    # File models
    "FileReadRequest",
    "FileReadResponse",
    "FileInfo",
    "FileListRequest",
    "FileListResponse",
    # Subagent models
    "SubagentResponse",
    "SubagentListResponse",
    "SubagentRunRequest",
    "SubagentRunResponse",
    # Config models
    "ModelConfig",
    "ToolsConfig",
    "ContextConfig",
    "SessionConfig",
    "ConfigResponse",
    "ConfigUpdateRequest",
    "ConfigUpdateResponse",
    # Event models
    "EventResponse",
    # Error models
    "ErrorResponse",
]
