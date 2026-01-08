"""File operation routes for zen-agent server.

This module provides endpoints for reading files and listing directory
contents within the configured workspace.

Requirements:
- 5.1: File read via GET /file/read
- 5.2: Directory listing via GET /file/list
- 5.3: Workspace path validation (403 for paths outside workspace)
- 5.4: File not found returns 404
- 1.6: Workspace scoping
"""

from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, HTTPException, Request, Query

from src.server.errors import (
    FileNotFoundError as ServerFileNotFoundError,
    DirectoryNotFoundError,
    FileAccessDeniedError,
    InvalidPathError,
)
from src.server.models import (
    FileReadResponse,
    FileListResponse,
    FileInfo,
)

router = APIRouter()


def _validate_workspace_path(workspace_dir: Path, requested_path: str) -> Path:
    """Validate that the requested path is within the workspace.
    
    Args:
        workspace_dir: The workspace root directory.
        requested_path: The path requested by the client.
    
    Returns:
        The resolved absolute path.
    
    Raises:
        HTTPException: 403 if path is outside workspace.
    """
    # Resolve the full path
    full_path = (workspace_dir / requested_path).resolve()
    
    # Check if the path is within the workspace
    try:
        full_path.relative_to(workspace_dir)
    except ValueError as exc:
        raise FileAccessDeniedError(requested_path) from exc
    
    return full_path


@router.get("/read", response_model=FileReadResponse)
async def read_file(
    request: Request,
    path: str = Query(..., description="Path to the file relative to workspace"),
    offset: int = Query(0, ge=0, description="Starting line offset (0-based)"),
    limit: int = Query(2000, ge=1, le=10000, description="Maximum number of lines to read"),
) -> FileReadResponse:
    """Read file content from the workspace.
    
    Args:
        request: The FastAPI request object.
        path: Path to the file relative to workspace.
        offset: Starting line offset (0-based).
        limit: Maximum number of lines to read.
    
    Returns:
        FileReadResponse with file content and metadata.
    
    Raises:
        HTTPException: 403 if path is outside workspace, 404 if file not found.
    """
    workspace_dir: Path = request.app.state.workspace_dir
    
    # Validate path is within workspace
    full_path = _validate_workspace_path(workspace_dir, path)
    
    # Check if file exists
    if not full_path.exists():
        raise ServerFileNotFoundError(path)
    
    # Check if it's a file (not a directory)
    if not full_path.is_file():
        raise InvalidPathError(path, "Path is not a file")
    
    # Read file content
    try:
        content = full_path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        # Try reading as binary and decode with errors='replace'
        content = full_path.read_bytes().decode("utf-8", errors="replace")
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error reading file: {str(e)}"
        )
    
    # Split into lines and apply offset/limit
    lines = content.splitlines(keepends=True)
    total_lines = len(lines)
    
    # Apply offset and limit
    selected_lines = lines[offset:offset + limit]
    content = "".join(selected_lines)
    
    return FileReadResponse(
        path=path,
        content=content,
        size=full_path.stat().st_size,
        lines=total_lines,
    )


@router.get("/list", response_model=FileListResponse)
async def list_directory(
    request: Request,
    path: str = Query(".", description="Path to the directory relative to workspace"),
    recursive: bool = Query(False, description="Whether to list recursively"),
) -> FileListResponse:
    """List directory contents within the workspace.
    
    Args:
        request: The FastAPI request object.
        path: Path to the directory relative to workspace.
        recursive: Whether to list recursively.
    
    Returns:
        FileListResponse with directory contents.
    
    Raises:
        HTTPException: 403 if path is outside workspace, 404 if directory not found.
    """
    workspace_dir: Path = request.app.state.workspace_dir
    
    # Validate path is within workspace
    full_path = _validate_workspace_path(workspace_dir, path)
    
    # Check if directory exists
    if not full_path.exists():
        raise DirectoryNotFoundError(path)
    
    # Check if it's a directory
    if not full_path.is_dir():
        raise InvalidPathError(path, "Path is not a directory")
    
    # List directory contents
    files: list[FileInfo] = []
    
    try:
        if recursive:
            # Recursive listing
            for item in full_path.rglob("*"):
                # Skip hidden files and directories
                if any(part.startswith(".") for part in item.parts):
                    continue
                
                rel_path = item.relative_to(workspace_dir)
                stat = item.stat()
                
                files.append(FileInfo(
                    name=item.name,
                    path=str(rel_path),
                    is_directory=item.is_dir(),
                    size=stat.st_size if item.is_file() else 0,
                    modified_at=datetime.fromtimestamp(stat.st_mtime),
                ))
        else:
            # Non-recursive listing
            for item in full_path.iterdir():
                # Skip hidden files and directories
                if item.name.startswith("."):
                    continue
                
                rel_path = item.relative_to(workspace_dir)
                stat = item.stat()
                
                files.append(FileInfo(
                    name=item.name,
                    path=str(rel_path),
                    is_directory=item.is_dir(),
                    size=stat.st_size if item.is_file() else 0,
                    modified_at=datetime.fromtimestamp(stat.st_mtime),
                ))
    except PermissionError as e:
        raise HTTPException(
            status_code=403,
            detail=f"Permission denied: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Error listing directory: {str(e)}"
        )
    
    # Sort files: directories first, then by name
    files.sort(key=lambda f: (not f.is_directory, f.name.lower()))
    
    return FileListResponse(
        path=path,
        files=files,
        total=len(files),
    )
