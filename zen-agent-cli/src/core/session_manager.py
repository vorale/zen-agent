"""Session manager for zen-agent-cli.

DEPRECATED: This module is deprecated and will be removed in a future version.
Use `src.session.ZenSessionManager` instead, which provides:
- Redis + S3 hybrid storage
- Strands SessionRepository compatibility
- Subagent support with shared sessions
- S3 JSONL for claudecodeui compatibility

Migration example:
    # Old code
    from src.core.session_manager import SessionManager
    manager = SessionManager(storage_dir)
    
    # New code
    from src.session import ZenSessionManager, ZenSessionRepository
    repository = ZenSessionRepository(redis_url="redis://localhost:6379")
    manager = ZenSessionManager(session_id, repository)
"""
import warnings
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .types import Session, Message, SessionStatus

# Emit deprecation warning on import
warnings.warn(
    "src.core.session_manager.SessionManager is deprecated. "
    "Use src.session.ZenSessionManager instead.",
    DeprecationWarning,
    stacklevel=2
)


class SessionNotFoundError(Exception):
    """Raised when a session is not found."""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        super().__init__(f"Session not found: {session_id}")


class SessionManager:
    """Manages conversation sessions with CRUD operations.
    
    This class provides methods for creating, reading, updating, and deleting
    sessions. Sessions are persisted to disk as JSON files.
    
    Attributes:
        storage_dir: Directory where session files are stored.
        sessions: In-memory cache of active sessions.
    
    Example:
        >>> manager = SessionManager(Path('/workspace/.sessions'))
        >>> session = manager.create_session(title="My Session")
        >>> session.id
        'abc123'
        >>> manager.get_session(session.id)
        Session(id='abc123', title='My Session', ...)
    """
    
    def __init__(self, storage_dir: Path | str):
        """Initialize the session manager.
        
        Args:
            storage_dir: Directory where session files will be stored.
        """
        self.storage_dir = Path(storage_dir) if isinstance(storage_dir, str) else storage_dir
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.sessions: dict[str, Session] = {}
        
        # Load existing sessions from disk
        self._load_sessions()
    
    def _load_sessions(self) -> None:
        """Load existing sessions from disk into memory."""
        for session_file in self.storage_dir.glob("session_*.json"):
            try:
                with open(session_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                session = self._dict_to_session(data)
                self.sessions[session.id] = session
            except (json.JSONDecodeError, KeyError, ValueError):
                # Skip corrupted session files
                continue
    
    def _session_to_dict(self, session: Session) -> dict[str, Any]:
        """Convert a Session to a dictionary for JSON serialization."""
        return {
            "id": session.id,
            "title": session.title,
            "created_at": session.created_at.isoformat(),
            "updated_at": session.updated_at.isoformat(),
            "status": session.status.value,
            "messages": [
                {
                    "id": msg.id,
                    "session_id": msg.session_id,
                    "role": msg.role,
                    "content": msg.content,
                    "created_at": msg.created_at.isoformat(),
                    "tokens": msg.tokens,
                    "tool_calls": msg.tool_calls,
                }
                for msg in session.messages
            ],
        }
    
    def _dict_to_session(self, data: dict[str, Any]) -> Session:
        """Convert a dictionary to a Session object."""
        messages = [
            Message(
                id=msg["id"],
                session_id=msg["session_id"],
                role=msg["role"],
                content=msg["content"],
                created_at=datetime.fromisoformat(msg["created_at"]),
                tokens=msg.get("tokens"),
                tool_calls=msg.get("tool_calls"),
            )
            for msg in data.get("messages", [])
        ]
        
        return Session(
            id=data["id"],
            title=data.get("title"),
            created_at=datetime.fromisoformat(data["created_at"]),
            updated_at=datetime.fromisoformat(data["updated_at"]),
            status=SessionStatus(data.get("status", "idle")),
            messages=messages,
        )
    
    def _save_session(self, session: Session) -> None:
        """Save a session to disk."""
        session_file = self.storage_dir / f"session_{session.id}.json"
        data = self._session_to_dict(session)
        
        with open(session_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
    
    def _get_session_file(self, session_id: str) -> Path:
        """Get the file path for a session."""
        return self.storage_dir / f"session_{session_id}.json"
    
    def create_session(self, title: str | None = None) -> Session:
        """Create a new session.
        
        Args:
            title: Optional title for the session.
        
        Returns:
            The newly created Session object.
        """
        session = Session(title=title)
        self.sessions[session.id] = session
        self._save_session(session)
        return session
    
    def get_session(self, session_id: str) -> Session:
        """Get a session by ID.
        
        Args:
            session_id: The ID of the session to retrieve.
        
        Returns:
            The Session object.
        
        Raises:
            SessionNotFoundError: If the session does not exist.
        """
        if session_id not in self.sessions:
            # Try to load from disk
            session_file = self._get_session_file(session_id)
            if session_file.exists():
                try:
                    with open(session_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    session = self._dict_to_session(data)
                    self.sessions[session_id] = session
                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    raise SessionNotFoundError(session_id) from e
            else:
                raise SessionNotFoundError(session_id)
        
        return self.sessions[session_id]
    
    def list_sessions(self) -> list[Session]:
        """List all sessions.
        
        Returns:
            List of all Session objects, sorted by updated_at descending.
        """
        return sorted(
            self.sessions.values(),
            key=lambda s: s.updated_at,
            reverse=True
        )
    
    def update_session(
        self,
        session_id: str,
        title: str | None = None,
        status: SessionStatus | None = None,
    ) -> Session:
        """Update a session's metadata.
        
        Args:
            session_id: The ID of the session to update.
            title: Optional new title.
            status: Optional new status.
        
        Returns:
            The updated Session object.
        
        Raises:
            SessionNotFoundError: If the session does not exist.
        """
        session = self.get_session(session_id)
        
        if title is not None:
            session.title = title
        if status is not None:
            session.status = status
        
        session.updated_at = datetime.now()
        self._save_session(session)
        
        return session
    
    def delete_session(self, session_id: str) -> bool:
        """Delete a session.
        
        Args:
            session_id: The ID of the session to delete.
        
        Returns:
            True if the session was deleted.
        
        Raises:
            SessionNotFoundError: If the session does not exist.
        """
        if session_id not in self.sessions:
            # Check if file exists
            session_file = self._get_session_file(session_id)
            if not session_file.exists():
                raise SessionNotFoundError(session_id)
        
        # Remove from memory
        if session_id in self.sessions:
            del self.sessions[session_id]
        
        # Remove from disk
        session_file = self._get_session_file(session_id)
        if session_file.exists():
            session_file.unlink()
        
        return True
    
    def add_message(
        self,
        session_id: str,
        role: str,
        content: str,
        tokens: dict[str, int] | None = None,
        tool_calls: list[dict[str, Any]] | None = None,
    ) -> Message:
        """Add a message to a session.
        
        Args:
            session_id: The ID of the session.
            role: The role of the message sender ('user' or 'assistant').
            content: The message content.
            tokens: Optional token usage information.
            tool_calls: Optional list of tool calls.
        
        Returns:
            The newly created Message object.
        
        Raises:
            SessionNotFoundError: If the session does not exist.
        """
        session = self.get_session(session_id)
        
        message = Message(
            session_id=session_id,
            role=role,  # type: ignore
            content=content,
            tokens=tokens,
            tool_calls=tool_calls,
        )
        
        session.messages.append(message)
        session.updated_at = datetime.now()
        self._save_session(session)
        
        return message
    
    def get_messages(self, session_id: str) -> list[Message]:
        """Get all messages in a session.
        
        Args:
            session_id: The ID of the session.
        
        Returns:
            List of Message objects in the session.
        
        Raises:
            SessionNotFoundError: If the session does not exist.
        """
        session = self.get_session(session_id)
        return session.messages
    
    def clear_messages(self, session_id: str) -> None:
        """Clear all messages in a session.
        
        Args:
            session_id: The ID of the session.
        
        Raises:
            SessionNotFoundError: If the session does not exist.
        """
        session = self.get_session(session_id)
        session.messages.clear()
        session.updated_at = datetime.now()
        self._save_session(session)
