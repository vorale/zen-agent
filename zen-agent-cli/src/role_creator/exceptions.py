"""
Custom exceptions for Role Creator.

This module defines the exception hierarchy for DPML-related errors:
- DPMLError: Base exception for all DPML errors
- ParseError: Raised when DPML content cannot be parsed
- ResourceNotFoundError: Raised when a referenced resource does not exist
- CircularReferenceError: Raised when a circular reference is detected
- ProtocolError: Raised when an unknown protocol is encountered
"""


class DPMLError(Exception):
    """Base exception for DPML-related errors.
    
    All other DPML exceptions inherit from this class, allowing
    callers to catch all DPML errors with a single except clause.
    """
    pass


class ParseError(DPMLError):
    """Raised when DPML content cannot be parsed.
    
    This exception is raised when:
    - XML tags are malformed (unclosed, invalid nesting)
    - Required content is missing
    - Content structure is invalid
    """
    
    def __init__(self, message: str, line: int = None, column: int = None):
        """Initialize ParseError with optional location information.
        
        Args:
            message: Description of the parse error
            line: Line number where the error occurred (optional)
            column: Column number where the error occurred (optional)
        """
        self.line = line
        self.column = column
        location = ""
        if line is not None:
            location = f" at line {line}"
            if column is not None:
                location += f", column {column}"
        super().__init__(f"{message}{location}")


class ResourceNotFoundError(DPMLError):
    """Raised when a referenced resource does not exist.
    
    This exception is raised when:
    - A required (@!) reference points to a non-existent resource
    - A resource path cannot be resolved
    """
    
    def __init__(self, resource_id: str, protocol: str = None, searched_paths: list = None):
        """Initialize ResourceNotFoundError with resource details.
        
        Args:
            resource_id: The identifier of the missing resource
            protocol: The protocol used to reference the resource (optional)
            searched_paths: List of paths that were searched (optional)
        """
        self.resource_id = resource_id
        self.protocol = protocol
        self.searched_paths = searched_paths or []
        
        message = f"Resource not found: {resource_id}"
        if protocol:
            message = f"Resource not found: {protocol}://{resource_id}"
        if searched_paths:
            paths_str = ", ".join(str(p) for p in searched_paths)
            message += f" (searched: {paths_str})"
        super().__init__(message)


class CircularReferenceError(DPMLError):
    """Raised when a circular reference is detected.
    
    This exception is raised when:
    - A reference chain forms a cycle (A → B → ... → A)
    - Prevents infinite loops during reference resolution
    """
    
    def __init__(self, reference_chain: list):
        """Initialize CircularReferenceError with the reference chain.
        
        Args:
            reference_chain: List of references forming the cycle
        """
        self.reference_chain = reference_chain
        chain_str = " → ".join(reference_chain)
        super().__init__(f"Circular reference detected: {chain_str}")


class ProtocolError(DPMLError):
    """Raised when an unknown protocol is encountered.
    
    This exception is raised when:
    - A reference uses an unregistered protocol
    - A protocol handler is not available
    """
    
    def __init__(self, protocol: str, available_protocols: list = None):
        """Initialize ProtocolError with protocol details.
        
        Args:
            protocol: The unknown protocol that was encountered
            available_protocols: List of valid protocols (optional)
        """
        self.protocol = protocol
        self.available_protocols = available_protocols or []
        
        message = f"Unknown protocol: {protocol}"
        if available_protocols:
            protocols_str = ", ".join(available_protocols)
            message += f" (available: {protocols_str})"
        super().__init__(message)
