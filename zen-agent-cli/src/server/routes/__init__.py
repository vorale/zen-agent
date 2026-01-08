"""Route handlers for the zen-agent server.

This package contains the FastAPI route handlers for all API endpoints.
"""

from src.server.routes.session import router as session_router
from src.server.routes.prompt import router as prompt_router
from src.server.routes.file import router as file_router
from src.server.routes.subagent import router as subagent_router
from src.server.routes.config import router as config_router
from src.server.routes.events import router as events_router

__all__ = [
    "session_router",
    "prompt_router",
    "file_router",
    "subagent_router",
    "config_router",
    "events_router",
]
