"""Core modules for zen-agent-cli.

This package contains the core logic extracted from cli.py to enable
reuse by both the CLI and the HTTP server.

Note: Session management has been moved to `src.session` module.
The SessionManager in this module is deprecated.
Use `src.session.ZenSessionManager` instead.
"""

from .types import (
    Session,
    Message,
    SessionStatus,
    StreamChunk,
    StreamChunkType,
    AgentEvent,
    ToolCall,
    TokenUsage,
)
from .config_loader import load_config, get_default_config, merge_config, ConfigError
from .session_manager import SessionManager, SessionNotFoundError  # Deprecated
from .agent_factory import AgentFactory

__all__ = [
    # Types
    "Session",
    "Message",
    "SessionStatus",
    "StreamChunk",
    "StreamChunkType",
    "AgentEvent",
    "ToolCall",
    "TokenUsage",
    # Config
    "load_config",
    "get_default_config",
    "merge_config",
    "ConfigError",
    # Session Manager (Deprecated - use src.session.ZenSessionManager)
    "SessionManager",
    "SessionNotFoundError",
    # Agent Factory
    "AgentFactory",
]
