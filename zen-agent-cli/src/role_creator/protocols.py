"""
Protocol handlers for Role Creator.

This module defines the protocol handler system for resolving resource references:
- ProtocolHandler: Abstract base class for all protocol handlers
- RoleProtocol: Handles role:// references
- ThoughtProtocol: Handles thought:// references
- ExecutionProtocol: Handles execution:// references
- KnowledgeProtocol: Handles knowledge:// references

Each protocol handler is responsible for resolving resource IDs to file paths
within the appropriate directory structure.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Any


@dataclass
class ProtocolInfo:
    """Information about a protocol handler.
    
    Attributes:
        name: Protocol name (e.g., "role", "thought")
        description: Human-readable description
        location_pattern: URI pattern (e.g., "role://{role_id}")
        examples: Example URIs for this protocol
    """
    name: str
    description: str
    location_pattern: str
    examples: List[str]


@dataclass
class ResolveContext:
    """Context for resolving resource references.
    
    Attributes:
        current_role_id: ID of the currently active role (for relative references)
        current_role_path: Path to the current role's directory
        package_path: Path to package-level resources
        project_path: Path to project-level resources
        user_path: Path to user-level resources
    """
    current_role_id: Optional[str] = None
    current_role_path: Optional[Path] = None
    package_path: Optional[Path] = None
    project_path: Optional[Path] = None
    user_path: Optional[Path] = None


class ProtocolHandler(ABC):
    """Abstract base class for protocol handlers.
    
    Protocol handlers are responsible for resolving resource references
    (e.g., role://nuwa, thought://first-principles) to actual file paths.
    
    Subclasses must implement:
    - get_protocol_info(): Return protocol metadata
    - resolve(): Resolve a resource ID to a file path
    """
    
    def __init__(self, name: str, options: Optional[Dict[str, Any]] = None):
        """Initialize the protocol handler.
        
        Args:
            name: Protocol name (e.g., "role", "thought")
            options: Optional configuration options
        """
        self.name = name
        self.options = options or {}
    
    @abstractmethod
    def get_protocol_info(self) -> ProtocolInfo:
        """Get information about this protocol.
        
        Returns:
            ProtocolInfo with name, description, pattern, and examples
        """
        pass
    
    @abstractmethod
    def resolve(self, resource_id: str, context: Optional[ResolveContext] = None) -> Path:
        """Resolve a resource ID to a file path.
        
        Args:
            resource_id: The resource identifier (e.g., "nuwa", "first-principles")
            context: Optional context for resolution (paths, current role, etc.)
        
        Returns:
            Path to the resolved resource file
        
        Raises:
            ResourceNotFoundError: If the resource cannot be found
            ProtocolError: If there's a protocol-specific error
        """
        pass
    
    def validate_resource_id(self, resource_id: str) -> bool:
        """Validate a resource ID format.
        
        Args:
            resource_id: The resource identifier to validate
        
        Returns:
            True if the resource ID is valid, False otherwise
        """
        if not resource_id or not isinstance(resource_id, str):
            return False
        # Allow alphanumeric, hyphens, underscores, forward slashes, dots, and commas
        import re
        return bool(re.match(r'^[a-zA-Z0-9_/.,\-]+$', resource_id))
    
    def _search_paths(self, context: Optional[ResolveContext]) -> List[Path]:
        """Get the list of paths to search for resources.
        
        Returns paths in priority order: user > project > package
        
        Args:
            context: Resolution context with path information
        
        Returns:
            List of paths to search, in priority order
        """
        paths = []
        if context:
            # User level has highest priority
            if context.user_path and context.user_path.exists():
                paths.append(context.user_path)
            # Project level is next
            if context.project_path and context.project_path.exists():
                paths.append(context.project_path)
            # Package level is lowest priority
            if context.package_path and context.package_path.exists():
                paths.append(context.package_path)
        return paths


class RoleProtocol(ProtocolHandler):
    """Protocol handler for role:// references.
    
    Resolves role references to the main role file within a role directory.
    Role files follow the pattern: {role_id}/{role_id}.role.md
    
    Example:
        role://nuwa -> {base_path}/role/nuwa/nuwa.role.md
    """
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize the role protocol handler."""
        super().__init__("role", options)
    
    def get_protocol_info(self) -> ProtocolInfo:
        """Get role protocol information."""
        return ProtocolInfo(
            name="role",
            description="AI role resource protocol",
            location_pattern="role://{role_id}",
            examples=[
                "role://nuwa",
                "role://luban",
                "role://assistant",
                "role://video-copywriter"
            ]
        )
    
    def resolve(self, resource_id: str, context: Optional[ResolveContext] = None) -> Path:
        """Resolve a role ID to its main role file path.
        
        Args:
            resource_id: The role identifier (e.g., "nuwa")
            context: Resolution context with search paths
        
        Returns:
            Path to the role's main .role.md file
        
        Raises:
            ResourceNotFoundError: If the role cannot be found
        """
        from .exceptions import ResourceNotFoundError
        
        if not self.validate_resource_id(resource_id):
            raise ResourceNotFoundError(resource_id, "role")
        
        search_paths = self._search_paths(context)
        searched = []
        
        for base_path in search_paths:
            # Look for role directory structure: role/{role_id}/{role_id}.role.md
            role_dir = base_path / "role" / resource_id
            role_file = role_dir / f"{resource_id}.role.md"
            searched.append(role_file)
            
            if role_file.exists():
                return role_file
        
        raise ResourceNotFoundError(resource_id, "role", searched)


class ThoughtProtocol(ProtocolHandler):
    """Protocol handler for thought:// references.
    
    Resolves thought references to thought files within the current role's
    thought directory or a global thought directory.
    
    Thought files follow the pattern: {role_dir}/thought/{thought_id}.thought.md
    
    Example:
        thought://first-principles -> {role_dir}/thought/first-principles.thought.md
    """
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize the thought protocol handler."""
        super().__init__("thought", options)
    
    def get_protocol_info(self) -> ProtocolInfo:
        """Get thought protocol information."""
        return ProtocolInfo(
            name="thought",
            description="Thinking pattern resource protocol",
            location_pattern="thought://{thought_id}",
            examples=[
                "thought://first-principles",
                "thought://occams-razor",
                "thought://semantic-gap"
            ]
        )
    
    def resolve(self, resource_id: str, context: Optional[ResolveContext] = None) -> Path:
        """Resolve a thought ID to its file path.
        
        First searches within the current role's thought directory,
        then falls back to global thought directories.
        
        Args:
            resource_id: The thought identifier (e.g., "first-principles")
            context: Resolution context with current role and search paths
        
        Returns:
            Path to the thought .thought.md file
        
        Raises:
            ResourceNotFoundError: If the thought cannot be found
        """
        from .exceptions import ResourceNotFoundError
        
        if not self.validate_resource_id(resource_id):
            raise ResourceNotFoundError(resource_id, "thought")
        
        searched = []
        
        # First, check within the current role's directory if context is set
        if context and context.current_role_path:
            thought_file = context.current_role_path / "thought" / f"{resource_id}.thought.md"
            searched.append(thought_file)
            if thought_file.exists():
                return thought_file
        
        # Fall back to searching in base paths
        search_paths = self._search_paths(context)
        for base_path in search_paths:
            # Check global thought directory
            thought_file = base_path / "thought" / f"{resource_id}.thought.md"
            searched.append(thought_file)
            if thought_file.exists():
                return thought_file
        
        raise ResourceNotFoundError(resource_id, "thought", searched)


class ExecutionProtocol(ProtocolHandler):
    """Protocol handler for execution:// references.
    
    Resolves execution references to execution files within the current role's
    execution directory or a global execution directory.
    
    Execution files follow the pattern: {role_dir}/execution/{execution_id}.execution.md
    
    Example:
        execution://role-creation-workflow -> {role_dir}/execution/role-creation-workflow.execution.md
    """
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize the execution protocol handler."""
        super().__init__("execution", options)
    
    def get_protocol_info(self) -> ProtocolInfo:
        """Get execution protocol information."""
        return ProtocolInfo(
            name="execution",
            description="Execution workflow resource protocol",
            location_pattern="execution://{execution_id}",
            examples=[
                "execution://role-creation-workflow",
                "execution://role-modification-workflow",
                "execution://memory-trigger"
            ]
        )
    
    def resolve(self, resource_id: str, context: Optional[ResolveContext] = None) -> Path:
        """Resolve an execution ID to its file path.
        
        First searches within the current role's execution directory,
        then falls back to global execution directories.
        
        Args:
            resource_id: The execution identifier (e.g., "role-creation-workflow")
            context: Resolution context with current role and search paths
        
        Returns:
            Path to the execution .execution.md file
        
        Raises:
            ResourceNotFoundError: If the execution cannot be found
        """
        from .exceptions import ResourceNotFoundError
        
        if not self.validate_resource_id(resource_id):
            raise ResourceNotFoundError(resource_id, "execution")
        
        searched = []
        
        # First, check within the current role's directory if context is set
        if context and context.current_role_path:
            execution_file = context.current_role_path / "execution" / f"{resource_id}.execution.md"
            searched.append(execution_file)
            if execution_file.exists():
                return execution_file
        
        # Fall back to searching in base paths
        search_paths = self._search_paths(context)
        for base_path in search_paths:
            # Check global execution directory
            execution_file = base_path / "execution" / f"{resource_id}.execution.md"
            searched.append(execution_file)
            if execution_file.exists():
                return execution_file
        
        raise ResourceNotFoundError(resource_id, "execution", searched)


class KnowledgeProtocol(ProtocolHandler):
    """Protocol handler for knowledge:// references.
    
    Resolves knowledge references to knowledge files within the current role's
    knowledge directory or a global knowledge directory.
    
    Knowledge files follow the pattern: {role_dir}/knowledge/{knowledge_id}.knowledge.md
    
    Example:
        knowledge://dpml-specification -> {role_dir}/knowledge/dpml-specification.knowledge.md
    """
    
    def __init__(self, options: Optional[Dict[str, Any]] = None):
        """Initialize the knowledge protocol handler."""
        super().__init__("knowledge", options)
    
    def get_protocol_info(self) -> ProtocolInfo:
        """Get knowledge protocol information."""
        return ProtocolInfo(
            name="knowledge",
            description="Knowledge resource protocol",
            location_pattern="knowledge://{knowledge_id}",
            examples=[
                "knowledge://dpml-specification",
                "knowledge://promptx-architecture",
                "knowledge://role-constraints"
            ]
        )
    
    def resolve(self, resource_id: str, context: Optional[ResolveContext] = None) -> Path:
        """Resolve a knowledge ID to its file path.
        
        First searches within the current role's knowledge directory,
        then falls back to global knowledge directories.
        
        Args:
            resource_id: The knowledge identifier (e.g., "dpml-specification")
            context: Resolution context with current role and search paths
        
        Returns:
            Path to the knowledge .knowledge.md file
        
        Raises:
            ResourceNotFoundError: If the knowledge cannot be found
        """
        from .exceptions import ResourceNotFoundError
        
        if not self.validate_resource_id(resource_id):
            raise ResourceNotFoundError(resource_id, "knowledge")
        
        searched = []
        
        # First, check within the current role's directory if context is set
        if context and context.current_role_path:
            knowledge_file = context.current_role_path / "knowledge" / f"{resource_id}.knowledge.md"
            searched.append(knowledge_file)
            if knowledge_file.exists():
                return knowledge_file
        
        # Fall back to searching in base paths
        search_paths = self._search_paths(context)
        for base_path in search_paths:
            # Check global knowledge directory
            knowledge_file = base_path / "knowledge" / f"{resource_id}.knowledge.md"
            searched.append(knowledge_file)
            if knowledge_file.exists():
                return knowledge_file
        
        raise ResourceNotFoundError(resource_id, "knowledge", searched)


# Protocol registry for easy access
PROTOCOL_HANDLERS: Dict[str, type] = {
    "role": RoleProtocol,
    "thought": ThoughtProtocol,
    "execution": ExecutionProtocol,
    "knowledge": KnowledgeProtocol,
}


def get_protocol_handler(protocol: str, options: Optional[Dict[str, Any]] = None) -> ProtocolHandler:
    """Get a protocol handler instance by name.
    
    Args:
        protocol: Protocol name (e.g., "role", "thought")
        options: Optional configuration options
    
    Returns:
        An instance of the appropriate protocol handler
    
    Raises:
        ProtocolError: If the protocol is not registered
    """
    from .exceptions import ProtocolError
    
    handler_class = PROTOCOL_HANDLERS.get(protocol)
    if handler_class is None:
        raise ProtocolError(protocol, list(PROTOCOL_HANDLERS.keys()))
    
    return handler_class(options)
