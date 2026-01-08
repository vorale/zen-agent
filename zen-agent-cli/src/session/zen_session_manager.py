"""Zen Session Manager - Extended Strands SessionManager with subagent support.

This module extends Strands RepositorySessionManager with:
- Subagent registration and hierarchy tracking
- S3 JSONL writing for claudecodeui compatibility
- Agent ID generation with hash for uniqueness

Reference: SESSION_ARCHITECTURE.md Section 5.2, 5.3
"""

import hashlib
import json
import logging
import time
from datetime import datetime
from typing import Any, Optional, TYPE_CHECKING

from strands.session.repository_session_manager import RepositorySessionManager
from strands.session.session_repository import SessionRepository
from strands.types.session import Session

if TYPE_CHECKING:
    from strands.agents.agent import Agent

logger = logging.getLogger(__name__)


import uuid


def generate_subagent_id(subagent_name: str) -> str:
    """Generate a unique subagent agent_id.

    Format: subagent_{name}_{short_hash}
    Example: subagent_researcher_a3f2b1

    Why hash?
    1. Same-name subagents created multiple times should be independent instances
    2. Concurrent execution - multiple same-type subagents in one session
    3. Historical tracing - distinguish subagents created at different times

    Args:
        subagent_name: The original subagent name (e.g., "researcher")

    Returns:
        Unique agent_id with hash suffix
    """
    # Use UUID4 for guaranteed uniqueness
    unique_str = f"{subagent_name}_{uuid.uuid4().hex}_{time.time_ns()}"
    short_hash = hashlib.sha256(unique_str.encode()).hexdigest()[:6]
    return f"subagent_{subagent_name}_{short_hash}"


class S3JsonlWriter:
    """S3 JSONL writer with buffering for claudecodeui compatibility.

    Writes messages in JSONL format to S3 for claudecodeui history display.
    Uses buffering to reduce S3 API calls.

    Storage path: s3://{bucket}/jsonl/{session_id}/{agent_id}.jsonl
    """

    def __init__(
        self,
        s3_client: Any,
        bucket: str,
        buffer_size: int = 10,
    ):
        """Initialize S3JsonlWriter.

        Args:
            s3_client: boto3 S3 client
            bucket: S3 bucket name
            buffer_size: Number of messages to buffer before flushing
        """
        self.s3 = s3_client
        self.bucket = bucket
        self.buffer_size = buffer_size
        self._buffer: dict[str, list[str]] = {}

    def _get_key(self, session_id: str, agent_id: str) -> str:
        """Get S3 key for JSONL file."""
        return f"jsonl/{session_id}/{agent_id}.jsonl"

    def append_message(
        self,
        session_id: str,
        agent_id: str,
        message: dict[str, Any],
    ) -> None:
        """Append a message to the JSONL buffer.

        Args:
            session_id: Session ID
            agent_id: Agent ID
            message: Message dict to append
        """
        key = self._get_key(session_id, agent_id)
        line = json.dumps(message, ensure_ascii=False) + "\n"

        if key not in self._buffer:
            self._buffer[key] = []
        self._buffer[key].append(line)

        # Flush if buffer is full
        if len(self._buffer[key]) >= self.buffer_size:
            self._flush(key)

    def _flush(self, key: str) -> None:
        """Flush buffer to S3."""
        if key not in self._buffer or not self._buffer[key]:
            return

        try:
            # Read existing content
            existing = ""
            try:
                response = self.s3.get_object(Bucket=self.bucket, Key=key)
                existing = response["Body"].read().decode("utf-8")
            except self.s3.exceptions.NoSuchKey:
                pass
            except Exception:
                # Key doesn't exist yet, that's fine
                pass

            # Append new content
            new_content = existing + "".join(self._buffer[key])

            # Write back to S3
            self.s3.put_object(
                Bucket=self.bucket,
                Key=key,
                Body=new_content.encode("utf-8"),
                ContentType="application/x-ndjson"
            )

            self._buffer[key] = []
            logger.debug("Flushed JSONL to S3: %s", key)

        except Exception as e:
            logger.error("S3 JSONL flush error for %s: %s", key, e)

    def flush_all(self) -> None:
        """Flush all buffers to S3."""
        for key in list(self._buffer.keys()):
            self._flush(key)


class ZenSessionManager(RepositorySessionManager):
    """Extended Strands SessionManager with Zen-specific features.

    Features:
    - Subagent registration with hierarchy tracking
    - S3 JSONL writing for claudecodeui compatibility
    - Query subagents by original name

    Attributes:
        session_id: The session ID
        session_repository: Underlying storage repository
        s3_bucket: S3 bucket for JSONL storage
        enable_jsonl: Whether to write JSONL files
    """

    def __init__(
        self,
        session_id: str,
        session_repository: SessionRepository,
        s3_bucket: Optional[str] = None,
        enable_jsonl: bool = True,
        **kwargs: Any,
    ):
        """Initialize ZenSessionManager.

        Args:
            session_id: Session ID
            session_repository: Underlying storage repository
            s3_bucket: S3 bucket for JSONL storage (optional)
            enable_jsonl: Whether to write JSONL files (default: True)
            **kwargs: Additional arguments for parent class
        """
        super().__init__(session_id, session_repository, **kwargs)

        self.s3_bucket = s3_bucket
        self.enable_jsonl = enable_jsonl and s3_bucket is not None
        self._jsonl_writer: Optional[S3JsonlWriter] = None
        self._subagent_metadata: dict[str, dict[str, Any]] = {}

        # Initialize JSONL writer if enabled
        if self.enable_jsonl and s3_bucket:
            try:
                import boto3
                s3_client = boto3.client("s3")
                self._jsonl_writer = S3JsonlWriter(s3_client, s3_bucket)
                logger.info("S3 JSONL writer initialized: bucket=%s", s3_bucket)
            except ImportError:
                logger.warning("boto3 not installed, JSONL writing disabled")
                self.enable_jsonl = False
            except Exception as e:
                logger.warning("Failed to initialize JSONL writer: %s", e)
                self.enable_jsonl = False

        # Load existing subagent metadata from session
        self._load_subagent_metadata()

    def _load_subagent_metadata(self) -> None:
        """Load subagent metadata from session.

        Note: Strands Session doesn't have a metadata attribute by default.
        We store subagent hierarchy in our own tracking dict.
        """
        # Strands Session doesn't have metadata attribute
        # We manage subagent metadata separately
        pass

    def _save_subagent_metadata(self) -> None:
        """Save subagent metadata.

        Note: Since Strands Session doesn't support custom metadata,
        we don't persist this to the session object. The hierarchy
        is tracked in memory and can be reconstructed from agent IDs.
        """
        # Log for debugging
        logger.debug(
            "Subagent metadata updated: %d subagents",
            len(self._subagent_metadata)
        )

    def register_subagent(
        self,
        subagent_id: str,
        subagent_name: str,
        parent_agent_id: str = "main",
        created_by_task: Optional[str] = None,
    ) -> None:
        """Register a subagent in the session hierarchy.

        Args:
            subagent_id: Unique subagent ID with hash (e.g., "subagent_researcher_a3f2b1")
            subagent_name: Original name (e.g., "researcher") for display/query
            parent_agent_id: Parent agent ID (default: "main")
            created_by_task: Task description that created this subagent
        """
        self._subagent_metadata[subagent_id] = {
            "name": subagent_name,
            "parent": parent_agent_id,
            "created_by_task": created_by_task,
            "created_at": datetime.now().isoformat(),
        }

        self._save_subagent_metadata()
        logger.info(
            "Registered subagent: %s (name=%s, parent=%s)",
            subagent_id, subagent_name, parent_agent_id
        )

    def get_subagents_by_name(self, name: str) -> list[str]:
        """Get all subagent IDs with the given original name.

        Args:
            name: Original subagent name (e.g., "researcher")

        Returns:
            List of subagent IDs matching the name
        """
        return [
            agent_id
            for agent_id, info in self._subagent_metadata.items()
            if info.get("name") == name
        ]

    def get_subagent_hierarchy(self) -> dict[str, dict[str, Any]]:
        """Get the complete subagent hierarchy.

        Returns:
            Dict mapping subagent_id to metadata
        """
        return self._subagent_metadata.copy()

    def get_all_subagent_ids(self) -> list[str]:
        """Get all registered subagent IDs.

        Returns:
            List of all subagent IDs
        """
        return list(self._subagent_metadata.keys())

    def append_message(self, message: dict, agent: "Agent", **kwargs: Any) -> None:
        """Append a message to the agent's session.

        Overrides parent to add JSONL writing.

        Args:
            message: Message to append
            agent: Agent the message belongs to
            **kwargs: Additional arguments
        """
        # Call parent implementation
        super().append_message(message, agent, **kwargs)

        # Write to JSONL if enabled
        if self._jsonl_writer:
            jsonl_message = self._format_jsonl_message(message, agent.agent_id)
            self._jsonl_writer.append_message(
                self.session_id,
                agent.agent_id,
                jsonl_message
            )

    def _format_jsonl_message(
        self,
        message: dict[str, Any],
        agent_id: str,
    ) -> dict[str, Any]:
        """Format a message for JSONL output.

        Args:
            message: Original message dict
            agent_id: Agent ID

        Returns:
            Formatted message for claudecodeui
        """
        role = message.get("role", "user")
        content = message.get("content", [])

        # Extract text content
        text = ""
        tool_use = []
        for block in content:
            if isinstance(block, dict):
                if "text" in block:
                    text += block["text"]
                elif "toolUse" in block:
                    tool_use.append(block)

        return {
            "type": "user" if role == "user" else "assistant",
            "sessionId": self.session_id,
            "agentId": agent_id,
            "timestamp": datetime.now().isoformat(),
            "message": {
                "role": role,
                "content": content,
            },
            "text": text,
            "toolUse": tool_use if tool_use else None,
        }

    def close(self) -> None:
        """Close the session manager and flush all buffers."""
        if self._jsonl_writer:
            self._jsonl_writer.flush_all()
            logger.info("Session manager closed, JSONL buffers flushed")


# Convenience function for creating a ZenSessionManager with ZenSessionRepository
def create_zen_session_manager(
    session_id: str,
    redis_url: Optional[str] = None,
    s3_bucket: Optional[str] = None,
    s3_prefix: str = "sessions/",
    enable_jsonl: bool = True,
    hot_message_limit: int = 50,
) -> ZenSessionManager:
    """Create a ZenSessionManager with ZenSessionRepository.

    Convenience function that creates both the repository and manager.

    Args:
        session_id: Session ID
        redis_url: Redis connection URL (optional)
        s3_bucket: S3 bucket name (optional)
        s3_prefix: S3 key prefix for session data
        enable_jsonl: Whether to write JSONL files
        hot_message_limit: Number of messages to keep in Redis

    Returns:
        Configured ZenSessionManager
    """
    from .zen_session_repository import ZenSessionRepository

    repository = ZenSessionRepository(
        redis_url=redis_url,
        s3_bucket=s3_bucket,
        s3_prefix=s3_prefix,
        hot_message_limit=hot_message_limit,
    )

    return ZenSessionManager(
        session_id=session_id,
        session_repository=repository,
        s3_bucket=s3_bucket,
        enable_jsonl=enable_jsonl,
    )
