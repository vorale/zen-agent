"""Simple file-based session management

DEPRECATED: This module is deprecated and will be removed in a future version.
Use `src.session.ZenSessionManager` instead, which provides:
- Redis + S3 hybrid storage
- Strands SessionRepository compatibility
- Subagent support with shared sessions
- S3 JSONL for claudecodeui compatibility

Migration example:
    # Old code
    from src.session_manager import SessionManager
    manager = SessionManager(sessions_dir)
    
    # New code
    from src.session import ZenSessionManager, ZenSessionRepository
    repository = ZenSessionRepository(redis_url="redis://localhost:6379")
    manager = ZenSessionManager(session_id, repository)
"""
import warnings
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

# Emit deprecation warning on import
warnings.warn(
    "src.session_manager.SessionManager is deprecated. "
    "Use src.session.ZenSessionManager instead.",
    DeprecationWarning,
    stacklevel=2
)


class SessionManager:
    def __init__(self, sessions_dir: Path):
        self.sessions_dir = Path(sessions_dir)
        self.sessions_dir.mkdir(exist_ok=True)
        self.current_session_id: Optional[str] = None
        
    def create_session(self) -> str:
        """Create new session and return session ID"""
        session_id = str(uuid.uuid4())[:8]
        self.current_session_id = session_id
        return session_id
    
    def save_session(self, messages: List[Dict], session_id: Optional[str] = None) -> str:
        """Save messages to session file"""
        if not session_id:
            session_id = self.current_session_id or self.create_session()
            
        session_data = {
            "session_id": session_id,
            "created_at": datetime.now().isoformat(),
            "messages": messages
        }
        
        session_file = self.sessions_dir / f"session_{session_id}.json"
        with open(session_file, 'w') as f:
            json.dump(session_data, f, indent=2)
            
        return session_id
    
    def load_session(self, session_id: str) -> Optional[List[Dict]]:
        """Load messages from session file"""
        session_file = self.sessions_dir / f"session_{session_id}.json"
        if not session_file.exists():
            return None
            
        with open(session_file, 'r') as f:
            session_data = json.load(f)
            
        self.current_session_id = session_id
        return session_data.get("messages", [])
    
    def list_sessions(self) -> List[Dict]:
        """List all available sessions"""
        sessions = []
        for session_file in self.sessions_dir.glob("session_*.json"):
            try:
                with open(session_file, 'r') as f:
                    data = json.load(f)
                sessions.append({
                    "session_id": data["session_id"],
                    "created_at": data["created_at"],
                    "message_count": len(data.get("messages", []))
                })
            except:
                continue
        return sorted(sessions, key=lambda x: x["created_at"], reverse=True)
