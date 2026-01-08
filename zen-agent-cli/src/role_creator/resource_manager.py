"""
Resource Manager for Role Creator.

This module provides the ResourceManager class that handles:
- Protocol-based resource resolution
- Multi-level resource discovery (package, project, user)
- Resource loading with context management
- Protocol handler registration

The ResourceManager is the central component for loading and discovering
DPML resources across different locations.
"""

import re
from pathlib import Path
from typing import Dict, List, Optional

from .models import ResourceInfo, LoadResult
from .exceptions import (
    ResourceNotFoundError,
    ProtocolError,
)
from .protocols import (
    ProtocolHandler,
    ResolveContext,
    RoleProtocol,
    ThoughtProtocol,
    ExecutionProtocol,
    KnowledgeProtocol,
)


# Reference pattern for parsing @[!?]protocol://resource syntax
REFERENCE_PATTERN = re.compile(
    r'@([!?]?)([a-zA-Z][a-zA-Z0-9_-]*):\/\/([a-zA-Z0-9_\/.,-]+?)(?=[\s\)\],]|$)'
)


class ResourceManager:
    """Manages resource discovery and loading across multiple levels.
    
    The ResourceManager provides:
    - Protocol handler registration and management
    - Resource loading by reference (e.g., '@!role://nuwa')
    - Resource discovery across package, project, and user levels
    - Context management for relative reference resolution
    
    Resource Resolution Priority (highest to lowest):
    1. User level (~/.promptx/resource/ or ~/.role_creator/resource/)
    2. Project level (.role_creator/resource/ or .promptx/resource/)
    3. Package level (built-in resources)
    
    Example:
        >>> manager = ResourceManager(
        ...     package_path=Path("./resources"),
        ...     project_path=Path("./.role_creator/resource"),
        ...     user_path=Path.home() / ".role_creator/resource"
        ... )
        >>> result = manager.load_resource("@!role://nuwa")
        >>> if result.success:
        ...     print(result.content)
    """
    
    def __init__(
        self,
        package_path: Optional[Path] = None,
        project_path: Optional[Path] = None,
        user_path: Optional[Path] = None
    ):
        """Initialize the ResourceManager.
        
        Args:
            package_path: Path to package-level resources (built-in)
            project_path: Path to project-level resources
            user_path: Path to user-level resources
        """
        self.package_path = Path(package_path) if package_path else None
        self.project_path = Path(project_path) if project_path else None
        self.user_path = Path(user_path) if user_path else None
        
        # Protocol handlers registry
        self._protocols: Dict[str, ProtocolHandler] = {}
        
        # Current role context for relative reference resolution
        self._current_role_id: Optional[str] = None
        self._current_role_path: Optional[Path] = None
        
        # Initialize default protocol handlers
        self._initialize_default_protocols()
    
    def _initialize_default_protocols(self) -> None:
        """Initialize the default protocol handlers."""
        self.register_protocol("role", RoleProtocol())
        self.register_protocol("thought", ThoughtProtocol())
        self.register_protocol("execution", ExecutionProtocol())
        self.register_protocol("knowledge", KnowledgeProtocol())
    
    def register_protocol(self, name: str, handler: ProtocolHandler) -> None:
        """Register a protocol handler.
        
        Args:
            name: Protocol name (e.g., "role", "thought")
            handler: Protocol handler instance
        
        Example:
            >>> manager.register_protocol("custom", CustomProtocol())
        """
        self._protocols[name] = handler
    
    def unregister_protocol(self, name: str) -> bool:
        """Unregister a protocol handler.
        
        Args:
            name: Protocol name to unregister
        
        Returns:
            True if the protocol was unregistered, False if it wasn't registered
        """
        if name in self._protocols:
            del self._protocols[name]
            return True
        return False
    
    def get_available_protocols(self) -> List[str]:
        """Get list of registered protocol names.
        
        Returns:
            List of protocol names
        """
        return list(self._protocols.keys())
    
    def supports_protocol(self, protocol: str) -> bool:
        """Check if a protocol is supported.
        
        Args:
            protocol: Protocol name to check
        
        Returns:
            True if the protocol is registered
        """
        return protocol in self._protocols
    
    def set_current_role_context(
        self,
        role_id: str,
        role_path: Path
    ) -> None:
        """Set the current role context for relative reference resolution.
        
        When loading a role, this context is used to resolve relative
        references (thought://, execution://, knowledge://) within
        the role's directory structure.
        
        Args:
            role_id: The ID of the current role
            role_path: Path to the role's directory
        
        Example:
            >>> manager.set_current_role_context(
            ...     "nuwa",
            ...     Path("./resources/role/nuwa")
            ... )
        """
        self._current_role_id = role_id
        self._current_role_path = Path(role_path) if role_path else None
    
    def clear_role_context(self) -> None:
        """Clear the current role context."""
        self._current_role_id = None
        self._current_role_path = None
    
    def _create_resolve_context(self) -> ResolveContext:
        """Create a ResolveContext with current settings.
        
        Returns:
            ResolveContext with all path and role information
        """
        return ResolveContext(
            current_role_id=self._current_role_id,
            current_role_path=self._current_role_path,
            package_path=self.package_path,
            project_path=self.project_path,
            user_path=self.user_path,
        )
    
    def _parse_reference(self, reference: str) -> tuple:
        """Parse a resource reference string.
        
        Supports formats:
        - @!protocol://resource (required reference)
        - @?protocol://resource (optional reference)
        - @protocol://resource (default reference)
        - protocol://resource (URL format)
        
        Args:
            reference: The reference string to parse
        
        Returns:
            Tuple of (priority, protocol, resource_id)
        
        Raises:
            ValueError: If the reference format is invalid
        """
        # Try DPML format first: @[!?]protocol://resource
        if reference.startswith('@'):
            match = REFERENCE_PATTERN.match(reference)
            if match:
                priority, protocol, resource_id = match.groups()
                return (priority, protocol, resource_id)
        
        # Try URL format: protocol://resource
        url_match = re.match(
            r'^([a-zA-Z][a-zA-Z0-9_-]*):\/\/([a-zA-Z0-9_\/.,-]+)$',
            reference
        )
        if url_match:
            protocol, resource_id = url_match.groups()
            return ('', protocol, resource_id)
        
        raise ValueError(f"Invalid reference format: {reference}")
    
    def load_resource(self, reference: str) -> LoadResult:
        """Load a resource by reference.
        
        Supports multiple reference formats:
        - @!role://nuwa (required DPML reference)
        - @?thought://first-principles (optional DPML reference)
        - role://nuwa (URL format)
        
        Args:
            reference: Resource reference string
        
        Returns:
            LoadResult with success status, content, and error info
        
        Example:
            >>> result = manager.load_resource("@!role://nuwa")
            >>> if result.success:
            ...     print(result.content)
            ... else:
            ...     print(f"Error: {result.error}")
        """
        try:
            # Parse the reference
            _priority, protocol, resource_id = self._parse_reference(reference)
            
            # Check if protocol is supported
            if not self.supports_protocol(protocol):
                raise ProtocolError(
                    protocol,
                    self.get_available_protocols()
                )
            
            # Get the protocol handler
            handler = self._protocols[protocol]
            
            # Create resolve context
            context = self._create_resolve_context()
            
            # Resolve the resource path
            resource_path = handler.resolve(resource_id, context)
            
            # Load the content
            content = resource_path.read_text(encoding='utf-8')
            
            return LoadResult(
                success=True,
                content=content,
                resource_id=resource_id,
            )
            
        except ResourceNotFoundError as e:
            # For optional references, return empty success
            if reference.startswith('@?'):
                return LoadResult(
                    success=True,
                    content='',
                    resource_id=e.resource_id,
                )
            return LoadResult(
                success=False,
                error=str(e),
                resource_id=e.resource_id if hasattr(e, 'resource_id') else None,
            )
        except ProtocolError as e:
            return LoadResult(
                success=False,
                error=str(e),
            )
        except ValueError as e:
            return LoadResult(
                success=False,
                error=str(e),
            )
        except Exception as e:  # noqa: BLE001
            return LoadResult(
                success=False,
                error=f"Failed to load resource: {e}",
            )
    
    def resolve_resource_path(
        self,
        protocol: str,
        resource_id: str
    ) -> Optional[Path]:
        """Resolve a resource to its file path without loading content.
        
        Args:
            protocol: Protocol name (e.g., "role", "thought")
            resource_id: Resource identifier
        
        Returns:
            Path to the resource file, or None if not found
        """
        if not self.supports_protocol(protocol):
            return None
        
        handler = self._protocols[protocol]
        context = self._create_resolve_context()
        
        try:
            return handler.resolve(resource_id, context)
        except ResourceNotFoundError:
            return None
    
    def discover_resources(
        self,
        protocol: Optional[str] = None
    ) -> List[ResourceInfo]:
        """Discover all available resources.
        
        Scans configured resource directories and returns information
        about all discovered resources.
        
        Args:
            protocol: Optional protocol filter. If provided, only
                     resources of that protocol type are returned.
        
        Returns:
            List of ResourceInfo objects describing discovered resources
        
        Example:
            >>> resources = manager.discover_resources()
            >>> for r in resources:
            ...     print(f"{r.protocol}://{r.id} ({r.source})")
            
            >>> roles = manager.discover_resources(protocol="role")
        """
        resources: List[ResourceInfo] = []
        
        # Define search paths with their source labels
        search_configs = [
            (self.package_path, "package"),
            (self.project_path, "project"),
            (self.user_path, "user"),
        ]
        
        for base_path, source in search_configs:
            if base_path is None or not base_path.exists():
                continue
            
            # Discover resources at this level
            level_resources = self._discover_at_path(base_path, source, protocol)
            resources.extend(level_resources)
        
        return resources
    
    def _discover_at_path(
        self,
        base_path: Path,
        source: str,
        protocol_filter: Optional[str] = None
    ) -> List[ResourceInfo]:
        """Discover resources at a specific path.
        
        Args:
            base_path: Base path to search
            source: Source label (package, project, user)
            protocol_filter: Optional protocol to filter by
        
        Returns:
            List of discovered ResourceInfo objects
        """
        resources: List[ResourceInfo] = []
        
        # Protocol to directory and file extension mappings
        protocol_configs = {
            "role": ("role", ".role.md"),
            "thought": ("thought", ".thought.md"),
            "execution": ("execution", ".execution.md"),
            "knowledge": ("knowledge", ".knowledge.md"),
        }
        
        # Determine if we should discover nested resources
        # Only discover nested when not filtering by a specific protocol
        discover_nested = protocol_filter is None
        
        # Filter protocols if specified
        if protocol_filter:
            if protocol_filter not in protocol_configs:
                return resources
            protocol_configs = {protocol_filter: protocol_configs[protocol_filter]}
        
        for protocol, (subdir, extension) in protocol_configs.items():
            resources.extend(
                self._discover_protocol_resources(
                    base_path, source, protocol, subdir, extension, discover_nested
                )
            )
        
        return resources
    
    def _discover_protocol_resources(
        self,
        base_path: Path,
        source: str,
        protocol: str,
        subdir: str,
        extension: str,
        discover_nested: bool = True
    ) -> List[ResourceInfo]:
        """Discover resources for a specific protocol.
        
        Args:
            base_path: Base path to search
            source: Source label
            protocol: Protocol name
            subdir: Subdirectory name (e.g., "role", "thought")
            extension: File extension (e.g., ".role.md")
            discover_nested: Whether to discover nested resources in role dirs
        
        Returns:
            List of discovered ResourceInfo objects
        """
        resources: List[ResourceInfo] = []
        
        if protocol == "role":
            # Roles have a special directory structure: role/{id}/{id}.role.md
            role_dir = base_path / subdir
            if role_dir.exists() and role_dir.is_dir():
                for item in role_dir.iterdir():
                    if item.is_dir():
                        role_file = item / f"{item.name}{extension}"
                        if role_file.exists():
                            resources.append(ResourceInfo(
                                id=item.name,
                                protocol=protocol,
                                path=role_file,
                                source=source,
                            ))
                        
                        # Also discover nested resources within role directories
                        # Only when not filtering by protocol
                        if discover_nested:
                            resources.extend(
                                self._discover_role_nested_resources(
                                    item, source
                                )
                            )
        else:
            # Other protocols: {protocol}/{id}.{protocol}.md
            protocol_dir = base_path / subdir
            if protocol_dir.exists() and protocol_dir.is_dir():
                for file_path in protocol_dir.glob(f"*{extension}"):
                    if file_path.is_file():
                        # Extract ID from filename
                        resource_id = file_path.name.replace(extension, "")
                        resources.append(ResourceInfo(
                            id=resource_id,
                            protocol=protocol,
                            path=file_path,
                            source=source,
                        ))
        
        return resources
    
    def _discover_role_nested_resources(
        self,
        role_dir: Path,
        source: str
    ) -> List[ResourceInfo]:
        """Discover nested resources within a role directory.
        
        Roles can contain thought/, execution/, and knowledge/ subdirectories
        with their own resources.
        
        Args:
            role_dir: Path to the role directory
            source: Source label
        
        Returns:
            List of discovered ResourceInfo objects
        """
        resources: List[ResourceInfo] = []
        
        nested_configs = [
            ("thought", ".thought.md"),
            ("execution", ".execution.md"),
            ("knowledge", ".knowledge.md"),
        ]
        
        for protocol, extension in nested_configs:
            nested_dir = role_dir / protocol
            if nested_dir.exists() and nested_dir.is_dir():
                for file_path in nested_dir.glob(f"*{extension}"):
                    if file_path.is_file():
                        resource_id = file_path.name.replace(extension, "")
                        resources.append(ResourceInfo(
                            id=resource_id,
                            protocol=protocol,
                            path=file_path,
                            source=source,
                        ))
        
        return resources
    
    def get_resource_info(
        self,
        protocol: str,
        resource_id: str
    ) -> Optional[ResourceInfo]:
        """Get information about a specific resource.
        
        Args:
            protocol: Protocol name
            resource_id: Resource identifier
        
        Returns:
            ResourceInfo if found, None otherwise
        """
        path = self.resolve_resource_path(protocol, resource_id)
        if path is None:
            return None
        
        # Determine source based on path
        source = self._determine_source(path)
        
        return ResourceInfo(
            id=resource_id,
            protocol=protocol,
            path=path,
            source=source,
        )
    
    def _determine_source(self, path: Path) -> str:
        """Determine the source level of a resource path.
        
        Args:
            path: Path to the resource
        
        Returns:
            Source label: "package", "project", or "user"
        """
        path_str = str(path.resolve())
        
        if self.user_path and path_str.startswith(str(self.user_path.resolve())):
            return "user"
        if self.project_path and path_str.startswith(str(self.project_path.resolve())):
            return "project"
        if self.package_path and path_str.startswith(str(self.package_path.resolve())):
            return "package"
        
        return "unknown"
