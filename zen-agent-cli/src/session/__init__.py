"""Zen Agent Session Management.

This module provides session management for zen-agent-cli, extending
Strands SessionRepository with Redis + S3 hybrid storage.

Key components:
- ZenSessionRepository: Redis (hot) + S3 (cold) hybrid storage
- ZenSessionManager: Extended session manager with subagent support and JSONL writing
- generate_subagent_id: Generate unique subagent IDs with hash suffix
- create_zen_session_manager: Convenience function to create manager with repository
"""

from .zen_session_repository import ZenSessionRepository, SessionException
from .zen_session_manager import (
    ZenSessionManager,
    generate_subagent_id,
    create_zen_session_manager,
    S3JsonlWriter,
)

__all__ = [
    "ZenSessionRepository",
    "ZenSessionManager",
    "SessionException",
    "generate_subagent_id",
    "create_zen_session_manager",
    "S3JsonlWriter",
]
