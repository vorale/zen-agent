"""Custom HTTP exceptions for zen-agent server.

This module defines custom HTTP exceptions that provide consistent
error responses across all API endpoints.

Requirements:
- 2.5: Non-existent session returns 404
- 5.3: Path outside workspace returns 403
- 5.4: File not found returns 404
- 7.3: Invalid config returns 400
"""

from fastapi import HTTPException


class SessionNotFoundError(HTTPException):
    """Raised when a requested session does not exist.
    
    Returns HTTP 404 Not Found.
    
    Requirement 2.5: WHEN a client requests a non-existent session,
    THE Zen_Server SHALL return a 404 error.
    
    Example:
        >>> raise SessionNotFoundError("abc123")
        HTTPException(status_code=404, detail="Session not found: abc123")
    """
    
    def __init__(self, session_id: str):
        """Initialize the exception.
        
        Args:
            session_id: The ID of the session that was not found.
        """
        super().__init__(
            status_code=404,
            detail=f"Session not found: {session_id}"
        )


class FileNotFoundError(HTTPException):
    """Raised when a requested file does not exist.
    
    Returns HTTP 404 Not Found.
    
    Requirement 5.4: WHEN the requested file does not exist,
    THE Zen_Server SHALL return a 404 error.
    
    Example:
        >>> raise FileNotFoundError("/path/to/missing.txt")
        HTTPException(status_code=404, detail="File not found: /path/to/missing.txt")
    """
    
    def __init__(self, path: str):
        """Initialize the exception.
        
        Args:
            path: The path of the file that was not found.
        """
        super().__init__(
            status_code=404,
            detail=f"File not found: {path}"
        )


class DirectoryNotFoundError(HTTPException):
    """Raised when a requested directory does not exist.
    
    Returns HTTP 404 Not Found.
    
    Example:
        >>> raise DirectoryNotFoundError("/path/to/missing/")
        HTTPException(status_code=404, detail="Directory not found: /path/to/missing/")
    """
    
    def __init__(self, path: str):
        """Initialize the exception.
        
        Args:
            path: The path of the directory that was not found.
        """
        super().__init__(
            status_code=404,
            detail=f"Directory not found: {path}"
        )


class FileAccessDeniedError(HTTPException):
    """Raised when access to a file or directory is denied.
    
    Returns HTTP 403 Forbidden. Used when a path resolves outside
    the configured workspace directory.
    
    Requirement 5.3: WHEN the requested path is outside the workspace,
    THE Zen_Server SHALL return a 403 error.
    
    Requirement 1.6: WHEN a workspace directory is specified,
    THE Zen_Server SHALL scope all file operations to that directory.
    
    Example:
        >>> raise FileAccessDeniedError("../../../etc/passwd")
        HTTPException(status_code=403, detail="Access denied: ../../../etc/passwd")
    """
    
    def __init__(self, path: str):
        """Initialize the exception.
        
        Args:
            path: The path that was denied access.
        """
        super().__init__(
            status_code=403,
            detail=f"Access denied: {path}"
        )


class InvalidConfigError(HTTPException):
    """Raised when invalid configuration is provided.
    
    Returns HTTP 400 Bad Request with validation details.
    
    Requirement 7.3: WHEN invalid configuration is provided,
    THE Zen_Server SHALL return a 400 error with validation details.
    
    Example:
        >>> raise InvalidConfigError("model.temperature must be between 0 and 2")
        HTTPException(status_code=400, detail={"error": "Invalid configuration", ...})
        
        >>> raise InvalidConfigError(["error1", "error2"])
        HTTPException(status_code=400, detail={"error": "Invalid configuration", ...})
    """
    
    def __init__(self, details: str | list[str]):
        """Initialize the exception.
        
        Args:
            details: Validation error message(s). Can be a single string
                or a list of error messages.
        """
        if isinstance(details, str):
            validation_errors = [details]
        else:
            validation_errors = details
        
        super().__init__(
            status_code=400,
            detail={
                "error": "Invalid configuration",
                "validation_errors": validation_errors,
            }
        )


class SubagentNotFoundError(HTTPException):
    """Raised when a requested subagent does not exist.
    
    Returns HTTP 404 Not Found.
    
    Example:
        >>> raise SubagentNotFoundError("my-subagent")
        HTTPException(status_code=404, detail="Subagent not found: my-subagent")
    """
    
    def __init__(self, name: str):
        """Initialize the exception.
        
        Args:
            name: The name of the subagent that was not found.
        """
        super().__init__(
            status_code=404,
            detail=f"Subagent not found: {name}"
        )


class InvalidPathError(HTTPException):
    """Raised when a path is invalid (e.g., not a file when file expected).
    
    Returns HTTP 400 Bad Request.
    
    Example:
        >>> raise InvalidPathError("/path/to/dir", "Path is not a file")
        HTTPException(status_code=400, detail="Path is not a file: /path/to/dir")
    """
    
    def __init__(self, path: str, reason: str = "Invalid path"):
        """Initialize the exception.
        
        Args:
            path: The invalid path.
            reason: Description of why the path is invalid.
        """
        super().__init__(
            status_code=400,
            detail=f"{reason}: {path}"
        )


class PromptProcessingError(HTTPException):
    """Raised when an error occurs during prompt processing.
    
    Returns HTTP 500 Internal Server Error.
    
    Example:
        >>> raise PromptProcessingError("Agent failed to respond")
        HTTPException(status_code=500, detail="Prompt processing error: Agent failed to respond")
    """
    
    def __init__(self, message: str):
        """Initialize the exception.
        
        Args:
            message: Description of the error.
        """
        super().__init__(
            status_code=500,
            detail=f"Prompt processing error: {message}"
        )
