"""JSONL session writer for zen-agent-cli.

DEPRECATED: This module is deprecated and will be removed in a future version.
Use `src.session.ZenSessionManager` with S3 JSONL support instead.

The new architecture stores JSONL files in S3 at:
    s3://{bucket}/jsonl/{session_id}/{agent_id}.jsonl

Migration example:
    # Old code
    from src.core.jsonl_session_writer import JsonlSessionWriter
    writer = JsonlSessionWriter(project_path, session_id)
    writer.write_user_message(content)
    
    # New code
    from src.session import ZenSessionManager, ZenSessionRepository
    repository = ZenSessionRepository(
        redis_url="redis://localhost:6379",
        s3_bucket="my-bucket"
    )
    manager = ZenSessionManager(session_id, repository, s3_bucket="my-bucket")
    # Messages are automatically written to S3 JSONL via append_message()

Sessions are stored in ~/.zen/projects/{project-name}/ directory,
mirroring the structure used by Claude CLI in ~/.claude/projects/.
"""
import warnings
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

# Emit deprecation warning on import
warnings.warn(
    "src.core.jsonl_session_writer.JsonlSessionWriter is deprecated. "
    "Use src.session.ZenSessionManager with S3 JSONL support instead.",
    DeprecationWarning,
    stacklevel=2
)


def get_project_name_from_path(project_path: str) -> str:
    """Convert a project path to a project name for storage.
    
    Replaces '/' with '-' to create a valid directory name.
    
    Args:
        project_path: Absolute path to the project directory.
    
    Returns:
        Project name suitable for use as a directory name.
    
    Example:
        >>> get_project_name_from_path('/Users/john/myproject')
        '-Users-john-myproject'
    """
    return project_path.replace('/', '-')


def get_zen_projects_dir() -> Path:
    """Get the zen projects directory path.
    
    Returns:
        Path to ~/.zen/projects/
    """
    return Path.home() / '.zen' / 'projects'


def ensure_project_dir(project_path: str) -> Path:
    """Ensure the project directory exists and return its path.
    
    Args:
        project_path: Absolute path to the project directory.
    
    Returns:
        Path to the project's session storage directory.
    """
    project_name = get_project_name_from_path(project_path)
    project_dir = get_zen_projects_dir() / project_name
    project_dir.mkdir(parents=True, exist_ok=True)
    return project_dir


class JsonlSessionWriter:
    """Writes session data in JSONL format for claudecodeui compatibility.
    
    This class writes session entries to JSONL files in the format expected
    by claudecodeui for displaying session history in the sidebar.
    
    Attributes:
        project_path: The absolute path to the project.
        session_id: The current session ID.
        jsonl_path: Path to the JSONL file for this session.
    
    Example:
        >>> writer = JsonlSessionWriter('/Users/john/myproject', 'session-123')
        >>> writer.write_user_message('Hello, how are you?')
        >>> writer.write_assistant_message('I am doing well!')
        >>> writer.write_summary('Greeting conversation')
    """
    
    def __init__(self, project_path: str, session_id: str):
        """Initialize the JSONL session writer.
        
        Args:
            project_path: Absolute path to the project directory.
            session_id: Unique identifier for the session.
        """
        self.project_path = project_path
        self.session_id = session_id
        self.project_dir = ensure_project_dir(project_path)
        self.jsonl_path = self.project_dir / f"{session_id}.jsonl"
        self._message_count = 0
        self._last_uuid: str | None = None
    
    def _generate_uuid(self) -> str:
        """Generate a unique message UUID."""
        return str(uuid.uuid4())
    
    def _write_entry(self, entry: dict[str, Any]) -> None:
        """Write a single entry to the JSONL file.
        
        Args:
            entry: Dictionary to write as a JSON line.
        """
        with open(self.jsonl_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
    
    def write_user_message(
        self,
        content: str,
        tokens: dict[str, int] | None = None,
    ) -> str:
        """Write a user message entry.
        
        Args:
            content: The user's message content.
            tokens: Optional token usage information.
        
        Returns:
            The UUID of the written message.
        """
        msg_uuid = self._generate_uuid()
        
        entry = {
            "type": "user",
            "sessionId": self.session_id,
            "uuid": msg_uuid,
            "parentUuid": self._last_uuid,
            "timestamp": datetime.now().isoformat(),
            "cwd": self.project_path,
            "message": {
                "role": "user",
                "content": [{"type": "text", "text": content}]
            }
        }
        
        if tokens:
            entry["tokens"] = tokens
        
        self._write_entry(entry)
        self._last_uuid = msg_uuid
        self._message_count += 1
        
        return msg_uuid
    
    def write_assistant_message(
        self,
        content: str,
        tokens: dict[str, int] | None = None,
        tool_use: list[dict[str, Any]] | None = None,
    ) -> str:
        """Write an assistant message entry.
        
        Args:
            content: The assistant's message content.
            tokens: Optional token usage information.
            tool_use: Optional list of tool use blocks.
        
        Returns:
            The UUID of the written message.
        """
        msg_uuid = self._generate_uuid()
        
        message_content = []
        if content:
            message_content.append({"type": "text", "text": content})
        if tool_use:
            message_content.extend(tool_use)
        
        entry = {
            "type": "assistant",
            "sessionId": self.session_id,
            "uuid": msg_uuid,
            "parentUuid": self._last_uuid,
            "timestamp": datetime.now().isoformat(),
            "cwd": self.project_path,
            "message": {
                "role": "assistant",
                "content": message_content
            }
        }
        
        if tokens:
            entry["tokens"] = tokens
        
        self._write_entry(entry)
        self._last_uuid = msg_uuid
        self._message_count += 1
        
        return msg_uuid
    
    def write_tool_result(
        self,
        tool_use_id: str,
        result: str,
        is_error: bool = False,
    ) -> str:
        """Write a tool result entry.
        
        Args:
            tool_use_id: The ID of the tool use this is a result for.
            result: The tool execution result.
            is_error: Whether the result is an error.
        
        Returns:
            The UUID of the written message.
        """
        msg_uuid = self._generate_uuid()
        
        entry = {
            "type": "user",
            "sessionId": self.session_id,
            "uuid": msg_uuid,
            "parentUuid": self._last_uuid,
            "timestamp": datetime.now().isoformat(),
            "cwd": self.project_path,
            "message": {
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": tool_use_id,
                    "content": result,
                    "is_error": is_error
                }]
            }
        }
        
        self._write_entry(entry)
        self._last_uuid = msg_uuid
        
        return msg_uuid
    
    def write_summary(self, summary: str) -> None:
        """Write a session summary entry.
        
        Args:
            summary: Summary text for the session.
        """
        entry = {
            "type": "summary",
            "sessionId": self.session_id,
            "leafUuid": self._last_uuid,
            "timestamp": datetime.now().isoformat(),
            "summary": summary
        }
        
        self._write_entry(entry)
    
    def finalize(self, summary: str | None = None) -> None:
        """Finalize the session by writing a summary if provided.
        
        Args:
            summary: Optional summary for the session.
        """
        if summary:
            self.write_summary(summary)
