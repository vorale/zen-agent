"""FastAPI application factory for zen-agent server.

This module provides the create_app function that sets up the FastAPI
application with all routes, middleware, and error handlers.
"""

from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.server.routes.session import router as session_router
from src.server.routes.prompt import router as prompt_router
from src.server.routes.file import router as file_router
from src.server.routes.subagent import router as subagent_router
from src.server.routes.config import router as config_router
from src.server.routes.events import router as events_router


def create_app(
    workspace_dir: str | Path = ".",
    config: dict | None = None
) -> FastAPI:
    """Create and configure the FastAPI application.
    
    Args:
        workspace_dir: The workspace directory for file operations.
        config: Optional configuration dictionary.
    
    Returns:
        Configured FastAPI application instance.
    """
    app = FastAPI(
        title="Zen Agent API",
        description="HTTP API for zen-agent-cli AI agent capabilities",
        version="0.1.0",
    )
    
    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Store workspace and config in app state
    app.state.workspace_dir = Path(workspace_dir).resolve()
    app.state.config = config or {}
    
    # Include routers
    app.include_router(session_router, prefix="/session", tags=["session"])
    app.include_router(prompt_router, prefix="/session", tags=["prompt"])
    app.include_router(file_router, prefix="/file", tags=["file"])
    app.include_router(subagent_router, prefix="/subagent", tags=["subagent"])
    app.include_router(config_router, prefix="/config", tags=["config"])
    app.include_router(events_router, tags=["events"])
    
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "ok"}
    
    return app
