"""Session management routes for zen-agent server.

This module provides REST API endpoints for session CRUD operations.

Requirements:
- 2.1: POST /session creates a new session
- 2.2: GET /session lists all sessions
- 2.3: GET /session/{id} gets session details
- 2.4: DELETE /session/{id} deletes a session
- 2.5: Non-existent session returns 404
"""

from fastapi import APIRouter, Request

from src.core.session_manager import SessionManager, SessionNotFoundError as CoreSessionNotFoundError
from src.server.errors import SessionNotFoundError
from src.server.models import (
    SessionCreateRequest,
    SessionResponse,
    SessionListResponse,
    SessionDeleteResponse,
)


router = APIRouter()


def get_session_manager(request: Request) -> SessionManager:
    """Get the session manager from app state."""
    if not hasattr(request.app.state, 'session_manager'):
        workspace_dir = request.app.state.workspace_dir
        sessions_dir = workspace_dir / ".sessions"
        request.app.state.session_manager = SessionManager(sessions_dir)
    return request.app.state.session_manager


@router.post("/", response_model=SessionResponse)
async def create_session(
    request: Request,
    body: SessionCreateRequest,
) -> SessionResponse:
    """Create a new session.
    
    Args:
        request: The FastAPI request object.
        body: The session creation request body.
    
    Returns:
        The created session details.
    
    Requirement 2.1: WHEN a client sends POST to `/session`, THE Zen_Server
    SHALL create a new session and return its ID.
    """
    manager = get_session_manager(request)
    session = manager.create_session(title=body.title)
    
    return SessionResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=session.message_count,
    )


@router.get("/", response_model=SessionListResponse)
async def list_sessions(request: Request) -> SessionListResponse:
    """List all sessions.
    
    Args:
        request: The FastAPI request object.
    
    Returns:
        List of all sessions.
    
    Requirement 2.2: WHEN a client sends GET to `/session`, THE Zen_Server
    SHALL return a list of all sessions.
    """
    manager = get_session_manager(request)
    sessions = manager.list_sessions()
    
    session_responses = [
        SessionResponse(
            id=s.id,
            title=s.title,
            created_at=s.created_at,
            updated_at=s.updated_at,
            message_count=s.message_count,
        )
        for s in sessions
    ]
    
    return SessionListResponse(
        sessions=session_responses,
        total=len(session_responses),
    )


@router.get("/{session_id}", response_model=SessionResponse)
async def get_session(request: Request, session_id: str) -> SessionResponse:
    """Get session details by ID.
    
    Args:
        request: The FastAPI request object.
        session_id: The ID of the session to retrieve.
    
    Returns:
        The session details.
    
    Raises:
        HTTPException: 404 if session not found.
    
    Requirement 2.3: WHEN a client sends GET to `/session/{id}`, THE Zen_Server
    SHALL return the session details.
    
    Requirement 2.5: WHEN a client requests a non-existent session, THE Zen_Server
    SHALL return a 404 error.
    """
    manager = get_session_manager(request)
    
    try:
        session = manager.get_session(session_id)
    except CoreSessionNotFoundError as exc:
        raise SessionNotFoundError(session_id) from exc
    
    return SessionResponse(
        id=session.id,
        title=session.title,
        created_at=session.created_at,
        updated_at=session.updated_at,
        message_count=session.message_count,
    )


@router.delete("/{session_id}", response_model=SessionDeleteResponse)
async def delete_session(request: Request, session_id: str) -> SessionDeleteResponse:
    """Delete a session.
    
    Args:
        request: The FastAPI request object.
        session_id: The ID of the session to delete.
    
    Returns:
        Success response.
    
    Raises:
        HTTPException: 404 if session not found.
    
    Requirement 2.4: WHEN a client sends DELETE to `/session/{id}`, THE Zen_Server
    SHALL delete the session and return success.
    
    Requirement 2.5: WHEN a client requests a non-existent session, THE Zen_Server
    SHALL return a 404 error.
    """
    manager = get_session_manager(request)
    
    try:
        manager.delete_session(session_id)
    except CoreSessionNotFoundError as exc:
        raise SessionNotFoundError(session_id) from exc
    
    return SessionDeleteResponse(
        success=True,
        message=f"Session {session_id} deleted successfully",
    )
