"""
Role Creator - Python implementation of DPML role loading and rendering.

This package provides core functionality for:
- Parsing DPML (Deepractice Prompt Markup Language) content
- Protocol-based resource resolution
- Role loading with reference expansion
- Semantic rendering for LLM context injection
"""

from pathlib import Path
from typing import Optional, Union

from .models import (
    Reference,
    TagContent,
    ParsedRole,
    ResourceInfo,
    LoadResult,
    LoadedRole,
)
from .exceptions import (
    DPMLError,
    ParseError,
    ResourceNotFoundError,
    CircularReferenceError,
    ProtocolError,
)
from .parser import DPMLParser
from .printer import DPMLPrinter
from .renderer import SemanticRenderer
from .protocols import (
    ProtocolHandler,
    ProtocolInfo,
    ResolveContext,
    RoleProtocol,
    ThoughtProtocol,
    ExecutionProtocol,
    KnowledgeProtocol,
    PROTOCOL_HANDLERS,
    get_protocol_handler,
)
from .resource_manager import ResourceManager
from .loader import RoleLoader


def load_role(
    role_id: str,
    *,
    package_path: Optional[Union[str, Path]] = None,
    project_path: Optional[Union[str, Path]] = None,
    user_path: Optional[Union[str, Path]] = None,
    render_mode: str = "semantic",
) -> LoadedRole:
    """Convenience function to load a role with minimal setup.
    
    This is the simplest way to load a role. It creates all necessary
    components (ResourceManager, DPMLParser, SemanticRenderer, RoleLoader)
    and loads the specified role with all references resolved.
    
    Args:
        role_id: The identifier of the role to load (e.g., "nuwa")
        package_path: Path to package-level resources (built-in)
        project_path: Path to project-level resources
        user_path: Path to user-level resources
        render_mode: Rendering mode ("semantic" or "xml")
    
    Returns:
        LoadedRole with the final merged content
    
    Raises:
        ResourceNotFoundError: If the role or a required reference is not found
        CircularReferenceError: If a circular reference is detected
    
    Example:
        >>> from role_creator import load_role
        >>> role = load_role("nuwa", package_path="./resources")
        >>> print(role.content)
        
        >>> # With multiple resource paths
        >>> role = load_role(
        ...     "custom-role",
        ...     package_path="./resources",
        ...     project_path="./.role_creator/resource",
        ...     user_path="~/.role_creator/resource"
        ... )
    """
    # Convert string paths to Path objects
    pkg_path = Path(package_path) if package_path else None
    proj_path = Path(project_path) if project_path else None
    usr_path = Path(user_path).expanduser() if user_path else None
    
    # Create components
    resource_manager = ResourceManager(
        package_path=pkg_path,
        project_path=proj_path,
        user_path=usr_path,
    )
    parser = DPMLParser()
    renderer = SemanticRenderer(render_mode=render_mode)
    
    # Create loader and load the role
    loader = RoleLoader(resource_manager, parser, renderer)
    return loader.load_role(role_id)


__all__ = [
    # Convenience function
    "load_role",
    # Parser
    "DPMLParser",
    # Printer
    "DPMLPrinter",
    # Renderer
    "SemanticRenderer",
    # Resource Manager
    "ResourceManager",
    # Role Loader
    "RoleLoader",
    # Protocol Handlers
    "ProtocolHandler",
    "ProtocolInfo",
    "ResolveContext",
    "RoleProtocol",
    "ThoughtProtocol",
    "ExecutionProtocol",
    "KnowledgeProtocol",
    "PROTOCOL_HANDLERS",
    "get_protocol_handler",
    # Models
    "Reference",
    "TagContent",
    "ParsedRole",
    "ResourceInfo",
    "LoadResult",
    "LoadedRole",
    # Exceptions
    "DPMLError",
    "ParseError",
    "ResourceNotFoundError",
    "CircularReferenceError",
    "ProtocolError",
]

__version__ = "0.1.0"
