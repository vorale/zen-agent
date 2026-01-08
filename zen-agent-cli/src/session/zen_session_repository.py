"""Zen Session Repository - Redis + S3 hybrid storage.

This module implements a SessionRepository that uses Redis for hot data
(recent messages, active sessions) and S3 for cold data (complete history).

Architecture:
- Redis: Hot data cache, stores recent N messages per agent
- S3: Cold storage, stores complete message history in Strands format

Reference: SESSION_ARCHITECTURE.md Section 5.1
"""

import json
import logging
from typing import Any, Optional, TYPE_CHECKING

from strands.session.session_repository import SessionRepository
from strands.types.session import Session, SessionAgent, SessionMessage

if TYPE_CHECKING:
    from strands.multiagent.base import MultiAgentBase

logger = logging.getLogger(__name__)

# Constants
SESSION_PREFIX = "session_"
AGENT_PREFIX = "agent_"
MESSAGE_PREFIX = "message_"
MULTI_AGENT_PREFIX = "multi_agent_"


class SessionException(Exception):
    """Exception raised for session-related errors."""


class ZenSessionRepository(SessionRepository):
    """Hybrid storage: Redis (hot data) + S3 (cold data).

    This repository implements a two-tier storage strategy:
    - Redis: Stores recent messages (configurable limit) for fast access
    - S3: Stores complete history for durability

    When reading, it first tries Redis, then falls back to S3.
    When writing, it writes to both Redis and S3.

    Attributes:
        redis: Redis client (optional, for hot data)
        s3: S3 client (optional, for cold data)
        s3_bucket: S3 bucket name
        s3_prefix: S3 key prefix for session data
        hot_message_limit: Number of recent messages to keep in Redis
    """

    def __init__(
        self,
        redis_url: Optional[str] = None,
        s3_bucket: Optional[str] = None,
        s3_prefix: str = "sessions/",
        hot_message_limit: int = 50,
        redis_ttl: int = 86400,
    ):
        """Initialize ZenSessionRepository.

        Args:
            redis_url: Redis connection URL (e.g., "redis://localhost:6379/0")
            s3_bucket: S3 bucket name for cold storage
            s3_prefix: S3 key prefix (default: "sessions/")
            hot_message_limit: Number of messages to keep in Redis (default: 50)
            redis_ttl: TTL for Redis keys in seconds (default: 24 hours)
        """
        self.s3_bucket = s3_bucket
        self.s3_prefix = s3_prefix.rstrip("/") + "/" if s3_prefix else ""
        self.hot_message_limit = hot_message_limit
        self.redis_ttl = redis_ttl

        # Initialize Redis client
        self.redis = None
        if redis_url:
            try:
                import redis as redis_lib
                self.redis = redis_lib.from_url(redis_url, decode_responses=True)
                logger.info("Redis client initialized: %s", redis_url)
            except ImportError:
                logger.warning("redis package not installed, Redis storage disabled")
            except Exception as e:
                logger.warning("Failed to connect to Redis: %s", e)

        # Initialize S3 client
        self.s3 = None
        if s3_bucket:
            try:
                import boto3
                self.s3 = boto3.client("s3")
                logger.info("S3 client initialized: bucket=%s", s3_bucket)
            except ImportError:
                logger.warning("boto3 package not installed, S3 storage disabled")
            except Exception as e:
                logger.warning("Failed to initialize S3 client: %s", e)

    # ========== Path/Key Helpers ==========

    def _get_session_s3_key(self, session_id: str) -> str:
        """Get S3 key for session metadata."""
        return f"{self.s3_prefix}{SESSION_PREFIX}{session_id}/session.json"

    def _get_agent_s3_key(self, session_id: str, agent_id: str) -> str:
        """Get S3 key for agent metadata."""
        return (
            f"{self.s3_prefix}{SESSION_PREFIX}{session_id}/"
            f"agents/{AGENT_PREFIX}{agent_id}/agent.json"
        )

    def _get_message_s3_key(
        self, session_id: str, agent_id: str, message_id: int
    ) -> str:
        """Get S3 key for a message."""
        return (
            f"{self.s3_prefix}{SESSION_PREFIX}{session_id}/"
            f"agents/{AGENT_PREFIX}{agent_id}/"
            f"messages/{MESSAGE_PREFIX}{message_id}.json"
        )

    def _get_multi_agent_s3_key(self, session_id: str, multi_agent_id: str) -> str:
        """Get S3 key for multi-agent state."""
        return (
            f"{self.s3_prefix}{SESSION_PREFIX}{session_id}/"
            f"multi_agents/{MULTI_AGENT_PREFIX}{multi_agent_id}/multi_agent.json"
        )

    def _get_redis_session_key(self, session_id: str) -> str:
        """Get Redis key for session metadata."""
        return f"session:{session_id}:metadata"

    def _get_redis_agent_key(self, session_id: str, agent_id: str) -> str:
        """Get Redis key for agent metadata."""
        return f"session:{session_id}:agent:{agent_id}:metadata"

    def _get_redis_messages_key(self, session_id: str, agent_id: str) -> str:
        """Get Redis key for agent messages list."""
        return f"session:{session_id}:agent:{agent_id}:messages"

    def _get_redis_message_key(
        self, session_id: str, agent_id: str, message_id: int
    ) -> str:
        """Get Redis key for a specific message."""
        return f"session:{session_id}:agent:{agent_id}:message:{message_id}"

    # ========== S3 Helpers ==========

    def _read_s3_object(self, key: str) -> Optional[dict[str, Any]]:
        """Read JSON object from S3."""
        if not self.s3 or not self.s3_bucket:
            return None

        try:
            response = self.s3.get_object(Bucket=self.s3_bucket, Key=key)
            content = response["Body"].read().decode("utf-8")
            return json.loads(content)
        except self.s3.exceptions.NoSuchKey:
            return None
        except Exception as e:
            logger.warning("S3 read error for %s: %s", key, e)
            return None

    def _write_s3_object(self, key: str, data: dict[str, Any]) -> bool:
        """Write JSON object to S3."""
        if not self.s3 or not self.s3_bucket:
            return False

        try:
            content = json.dumps(data, indent=2, ensure_ascii=False)
            self.s3.put_object(
                Bucket=self.s3_bucket,
                Key=key,
                Body=content.encode("utf-8"),
                ContentType="application/json"
            )
            return True
        except Exception as e:
            logger.error("S3 write error for %s: %s", key, e)
            return False

    def _delete_s3_prefix(self, prefix: str) -> bool:
        """Delete all objects under an S3 prefix."""
        if not self.s3 or not self.s3_bucket:
            return False

        try:
            paginator = self.s3.get_paginator("list_objects_v2")
            pages = paginator.paginate(Bucket=self.s3_bucket, Prefix=prefix)

            objects_to_delete = []
            for page in pages:
                if "Contents" in page:
                    objects_to_delete.extend(
                        [{"Key": obj["Key"]} for obj in page["Contents"]]
                    )

            if objects_to_delete:
                for i in range(0, len(objects_to_delete), 1000):
                    batch = objects_to_delete[i:i + 1000]
                    self.s3.delete_objects(
                        Bucket=self.s3_bucket, Delete={"Objects": batch}
                    )

            return True
        except Exception as e:
            logger.error("S3 delete error for prefix %s: %s", prefix, e)
            return False

    # ========== Redis Helpers ==========

    def _read_redis(self, key: str) -> Optional[dict[str, Any]]:
        """Read JSON from Redis."""
        if not self.redis:
            return None

        try:
            data = self.redis.get(key)
            if data:
                return json.loads(data)
            return None
        except Exception as e:
            logger.warning("Redis read error for %s: %s", key, e)
            return None

    def _write_redis(self, key: str, data: dict[str, Any]) -> bool:
        """Write JSON to Redis with TTL."""
        if not self.redis:
            return False

        try:
            self.redis.setex(key, self.redis_ttl, json.dumps(data, ensure_ascii=False))
            return True
        except Exception as e:
            logger.error("Redis write error for %s: %s", key, e)
            return False

    def _delete_redis(self, key: str) -> bool:
        """Delete a Redis key."""
        if not self.redis:
            return False

        try:
            self.redis.delete(key)
            return True
        except Exception as e:
            logger.error("Redis delete error for %s: %s", key, e)
            return False

    # ========== Session Methods ==========

    def create_session(self, session: Session, **kwargs: Any) -> Session:
        """Create a new session."""
        session_dict = session.to_dict()

        # Write to S3 (cold storage)
        s3_key = self._get_session_s3_key(session.session_id)
        if self.s3:
            existing = self._read_s3_object(s3_key)
            if existing:
                raise SessionException(
                    f"Session {session.session_id} already exists"
                )
            self._write_s3_object(s3_key, session_dict)

        # Write to Redis (hot cache)
        redis_key = self._get_redis_session_key(session.session_id)
        self._write_redis(redis_key, session_dict)

        return session

    def read_session(self, session_id: str, **kwargs: Any) -> Optional[Session]:
        """Read session data."""
        # Try Redis first (hot cache)
        redis_key = self._get_redis_session_key(session_id)
        data = self._read_redis(redis_key)

        # Fall back to S3 (cold storage)
        if data is None:
            s3_key = self._get_session_s3_key(session_id)
            data = self._read_s3_object(s3_key)

            # Warm up Redis cache if found in S3
            if data and self.redis:
                self._write_redis(redis_key, data)

        if data is None:
            return None

        return Session.from_dict(data)

    def delete_session(self, session_id: str, **kwargs: Any) -> None:
        """Delete session and all associated data."""
        # Delete from S3
        s3_prefix = f"{self.s3_prefix}{SESSION_PREFIX}{session_id}/"
        self._delete_s3_prefix(s3_prefix)

        # Delete from Redis (pattern match all related keys)
        if self.redis:
            try:
                pattern = f"session:{session_id}:*"
                keys = list(self.redis.scan_iter(match=pattern))
                if keys:
                    self.redis.delete(*keys)
            except Exception as e:
                logger.error("Redis delete error for session %s: %s", session_id, e)

    # ========== Agent Methods ==========

    def create_agent(
        self, session_id: str, session_agent: SessionAgent, **kwargs: Any
    ) -> None:
        """Create a new agent in the session."""
        agent_dict = session_agent.to_dict()
        agent_id = session_agent.agent_id

        # Write to S3
        s3_key = self._get_agent_s3_key(session_id, agent_id)
        self._write_s3_object(s3_key, agent_dict)

        # Write to Redis
        redis_key = self._get_redis_agent_key(session_id, agent_id)
        self._write_redis(redis_key, agent_dict)

    def read_agent(
        self, session_id: str, agent_id: str, **kwargs: Any
    ) -> Optional[SessionAgent]:
        """Read agent data."""
        # Try Redis first
        redis_key = self._get_redis_agent_key(session_id, agent_id)
        data = self._read_redis(redis_key)

        # Fall back to S3
        if data is None:
            s3_key = self._get_agent_s3_key(session_id, agent_id)
            data = self._read_s3_object(s3_key)

            # Warm up Redis cache
            if data and self.redis:
                self._write_redis(redis_key, data)

        if data is None:
            return None

        return SessionAgent.from_dict(data)

    def update_agent(
        self, session_id: str, session_agent: SessionAgent, **kwargs: Any
    ) -> None:
        """Update agent data."""
        agent_id = session_agent.agent_id

        # Check if agent exists
        previous_agent = self.read_agent(session_id, agent_id)
        if previous_agent is None:
            raise SessionException(
                f"Agent {agent_id} in session {session_id} does not exist"
            )

        # Preserve creation timestamp
        session_agent.created_at = previous_agent.created_at
        agent_dict = session_agent.to_dict()

        # Update S3
        s3_key = self._get_agent_s3_key(session_id, agent_id)
        self._write_s3_object(s3_key, agent_dict)

        # Update Redis
        redis_key = self._get_redis_agent_key(session_id, agent_id)
        self._write_redis(redis_key, agent_dict)

    # ========== Message Methods ==========

    def create_message(
        self,
        session_id: str,
        agent_id: str,
        session_message: SessionMessage,
        **kwargs: Any
    ) -> None:
        """Create a new message for the agent."""
        message_dict = session_message.to_dict()
        message_id = session_message.message_id

        # Write to S3 (complete history)
        s3_key = self._get_message_s3_key(session_id, agent_id, message_id)
        self._write_s3_object(s3_key, message_dict)

        # Write to Redis (hot cache with limit)
        if self.redis:
            try:
                # Store individual message
                msg_key = self._get_redis_message_key(session_id, agent_id, message_id)
                self._write_redis(msg_key, message_dict)

                # Add to messages list and trim to limit
                list_key = self._get_redis_messages_key(session_id, agent_id)
                self.redis.rpush(list_key, message_id)
                self.redis.ltrim(list_key, -self.hot_message_limit, -1)
                self.redis.expire(list_key, self.redis_ttl)
            except Exception as e:
                logger.error("Redis message write error: %s", e)

    def read_message(
        self,
        session_id: str,
        agent_id: str,
        message_id: int,
        **kwargs: Any
    ) -> Optional[SessionMessage]:
        """Read message data."""
        # Try Redis first
        redis_key = self._get_redis_message_key(session_id, agent_id, message_id)
        data = self._read_redis(redis_key)

        # Fall back to S3
        if data is None:
            s3_key = self._get_message_s3_key(session_id, agent_id, message_id)
            data = self._read_s3_object(s3_key)

            # Warm up Redis cache
            if data and self.redis:
                self._write_redis(redis_key, data)

        if data is None:
            return None

        return SessionMessage.from_dict(data)

    def update_message(
        self,
        session_id: str,
        agent_id: str,
        session_message: SessionMessage,
        **kwargs: Any
    ) -> None:
        """Update message data."""
        message_id = session_message.message_id

        # Check if message exists
        previous_message = self.read_message(session_id, agent_id, message_id)
        if previous_message is None:
            raise SessionException(f"Message {message_id} does not exist")

        # Preserve creation timestamp
        session_message.created_at = previous_message.created_at
        message_dict = session_message.to_dict()

        # Update S3
        s3_key = self._get_message_s3_key(session_id, agent_id, message_id)
        self._write_s3_object(s3_key, message_dict)

        # Update Redis
        redis_key = self._get_redis_message_key(session_id, agent_id, message_id)
        self._write_redis(redis_key, message_dict)

    def list_messages(
        self,
        session_id: str,
        agent_id: str,
        limit: Optional[int] = None,
        offset: int = 0,
        **kwargs: Any
    ) -> list[SessionMessage]:
        """List messages for an agent with pagination."""
        messages: list[SessionMessage] = []

        # Try to get message IDs from Redis first
        if self.redis:
            try:
                list_key = self._get_redis_messages_key(session_id, agent_id)
                message_ids = self.redis.lrange(list_key, 0, -1)

                if message_ids:
                    # Apply pagination
                    if limit is not None:
                        message_ids = message_ids[offset:offset + limit]
                    else:
                        message_ids = message_ids[offset:]

                    # Load messages from Redis/S3
                    for msg_id in message_ids:
                        msg = self.read_message(session_id, agent_id, int(msg_id))
                        if msg:
                            messages.append(msg)

                    if messages:
                        return messages
            except Exception as e:
                logger.warning("Redis list_messages error: %s", e)

        # Fall back to S3 listing
        if self.s3 and self.s3_bucket:
            try:
                prefix = (
                    f"{self.s3_prefix}{SESSION_PREFIX}{session_id}/"
                    f"agents/{AGENT_PREFIX}{agent_id}/messages/"
                )
                paginator = self.s3.get_paginator("list_objects_v2")
                pages = paginator.paginate(Bucket=self.s3_bucket, Prefix=prefix)

                # Collect message indices
                message_index_keys: list[tuple[int, str]] = []
                for page in pages:
                    if "Contents" in page:
                        for obj in page["Contents"]:
                            key = obj["Key"]
                            if key.endswith(".json") and MESSAGE_PREFIX in key:
                                filename = key.split("/")[-1]
                                idx = int(
                                    filename[len(MESSAGE_PREFIX):-5]
                                )
                                message_index_keys.append((idx, key))

                # Sort by index
                message_keys = [k for _, k in sorted(message_index_keys)]

                # Apply pagination
                if limit is not None:
                    message_keys = message_keys[offset:offset + limit]
                else:
                    message_keys = message_keys[offset:]

                # Load messages
                for key in message_keys:
                    data = self._read_s3_object(key)
                    if data:
                        messages.append(SessionMessage.from_dict(data))

            except Exception as e:
                logger.error("S3 list_messages error: %s", e)

        return messages

    # ========== Multi-Agent Methods ==========

    def create_multi_agent(
        self, session_id: str, multi_agent: "MultiAgentBase", **kwargs: Any
    ) -> None:
        """Create a new multiagent state in the session."""
        multi_agent_id = multi_agent.id
        state_dict = multi_agent.serialize_state()

        # Write to S3
        s3_key = self._get_multi_agent_s3_key(session_id, multi_agent_id)
        self._write_s3_object(s3_key, state_dict)

    def read_multi_agent(
        self, session_id: str, multi_agent_id: str, **kwargs: Any
    ) -> Optional[dict[str, Any]]:
        """Read multi-agent state."""
        s3_key = self._get_multi_agent_s3_key(session_id, multi_agent_id)
        return self._read_s3_object(s3_key)

    def update_multi_agent(
        self, session_id: str, multi_agent: "MultiAgentBase", **kwargs: Any
    ) -> None:
        """Update multi-agent state."""
        multi_agent_id = multi_agent.id

        # Check if exists
        previous_state = self.read_multi_agent(session_id, multi_agent_id)
        if previous_state is None:
            raise SessionException(
                f"MultiAgent state {multi_agent_id} in session {session_id} "
                "does not exist"
            )

        state_dict = multi_agent.serialize_state()
        s3_key = self._get_multi_agent_s3_key(session_id, multi_agent_id)
        self._write_s3_object(s3_key, state_dict)
