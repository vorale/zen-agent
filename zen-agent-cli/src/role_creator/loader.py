"""
Role Loader for Role Creator.

This module provides the RoleLoader class that orchestrates the complete
role loading process:
- Loading role files via ResourceManager
- Parsing DPML content via DPMLParser
- Resolving references recursively with cycle detection
- Rendering final content via SemanticRenderer
"""

from typing import Set, Optional

from .models import LoadedRole
from .parser import DPMLParser
from .renderer import SemanticRenderer
from .resource_manager import ResourceManager
from .exceptions import CircularReferenceError, ResourceNotFoundError


class RoleLoader:
    """Orchestrates role loading with reference resolution.
    
    The RoleLoader coordinates the complete role loading process:
    1. Load the main role file via ResourceManager
    2. Parse the content to extract references via DPMLParser
    3. Recursively resolve all @! references (with cycle detection)
    4. Render the final content via SemanticRenderer
    
    Example:
        >>> loader = RoleLoader(resource_manager, parser, renderer)
        >>> role = loader.load_role("nuwa")
        >>> print(role.content)
    """
    
    def __init__(
        self,
        resource_manager: ResourceManager,
        parser: DPMLParser,
        renderer: SemanticRenderer
    ):
        """Initialize the RoleLoader.
        
        Args:
            resource_manager: ResourceManager for loading resources
            parser: DPMLParser for parsing DPML content
            renderer: SemanticRenderer for rendering final content
        """
        self.resource_manager = resource_manager
        self.parser = parser
        self.renderer = renderer
    
    def load_role(self, role_id: str) -> LoadedRole:
        """Load a role with all references resolved and rendered.
        
        This is the main entry point for loading a role. It:
        1. Loads the main role file
        2. Sets up the role context for relative references
        3. Recursively resolves all @! references
        4. Renders the final content with semantic headers
        
        Args:
            role_id: The identifier of the role to load (e.g., "nuwa")
        
        Returns:
            LoadedRole with the final merged content
        
        Raises:
            ResourceNotFoundError: If the role or a required reference is not found
            CircularReferenceError: If a circular reference is detected
        
        Example:
            >>> role = loader.load_role("nuwa")
            >>> print(f"Loaded {role.references_loaded} references")
        """
        # Create a reference string for the role
        role_ref = f"@!role://{role_id}"
        
        # Load the main role file
        result = self.resource_manager.load_resource(role_ref)
        
        if not result.success:
            raise ResourceNotFoundError(role_id, "role")
        
        # Get the role path for context
        role_path = self.resource_manager.resolve_resource_path("role", role_id)
        if role_path:
            # Set context to the role's directory (parent of the .role.md file)
            self.resource_manager.set_current_role_context(role_id, role_path.parent)
        
        # Track visited references for cycle detection
        visited: Set[str] = set()
        visited.add(f"role://{role_id}")
        
        # Resolve all references recursively
        content, ref_count = self._resolve_references(result.content, visited)
        
        # Render the final content
        rendered_content = self.renderer.render(content)
        
        # Clear the role context
        self.resource_manager.clear_role_context()
        
        return LoadedRole(
            role_id=role_id,
            content=rendered_content,
            references_loaded=ref_count,
        )
    
    def _resolve_references(
        self,
        content: str,
        visited: Set[str]
    ) -> tuple:
        """Recursively resolve all @! references, detecting cycles.
        
        For each reference found in the content:
        1. Check if it creates a cycle (already visited)
        2. Load the referenced resource
        3. Recursively resolve references in the loaded content
        4. Substitute the reference with the rendered content
        
        Args:
            content: The content containing references to resolve
            visited: Set of already-visited reference keys for cycle detection
        
        Returns:
            Tuple of (resolved_content, reference_count)
        
        Raises:
            CircularReferenceError: If a circular reference is detected
            ResourceNotFoundError: If a required reference is not found
        """
        if not content:
            return content, 0
        
        # Extract all references from the content
        references = self.parser.extract_references(content)
        
        if not references:
            return content, 0
        
        total_refs = 0
        result = content
        
        # Process references in reverse order to maintain positions
        for ref in reversed(references):
            ref_key = f"{ref.protocol}://{ref.resource}"
            
            # Check for circular reference
            if ref_key in visited:
                chain = list(visited) + [ref_key]
                raise CircularReferenceError(chain)
            
            # Load the referenced resource
            load_result = self.resource_manager.load_resource(ref.full_match)
            
            if not load_result.success:
                if ref.is_required:
                    raise ResourceNotFoundError(ref.resource, ref.protocol)
                # For optional references, just remove the reference marker
                result = result.replace(ref.full_match, "")
                continue
            
            # Add to visited set for cycle detection
            visited.add(ref_key)
            
            # Recursively resolve references in the loaded content
            resolved_content, nested_refs = self._resolve_references(
                load_result.content, visited
            )
            
            # Remove from visited after processing (allow same ref in different branches)
            visited.discard(ref_key)
            
            # Wrap the content with semantic header
            wrapped_content = self.renderer.wrap_reference_content(
                ref.protocol,
                ref.resource,
                resolved_content
            )
            
            # Substitute the reference with the resolved content
            result = result.replace(ref.full_match, wrapped_content)
            
            total_refs += 1 + nested_refs
        
        return result, total_refs
    
    def load_resource_content(
        self,
        protocol: str,
        resource_id: str,
        visited: Optional[Set[str]] = None
    ) -> str:
        """Load and resolve a single resource's content.
        
        Utility method for loading a specific resource with reference
        resolution. Useful for loading individual thought, execution,
        or knowledge files.
        
        Args:
            protocol: The protocol type (e.g., "thought", "execution")
            resource_id: The resource identifier
            visited: Optional set of visited references for cycle detection
        
        Returns:
            The resolved and rendered content
        
        Raises:
            ResourceNotFoundError: If the resource is not found
            CircularReferenceError: If a circular reference is detected
        """
        ref_str = f"@!{protocol}://{resource_id}"
        
        result = self.resource_manager.load_resource(ref_str)
        
        if not result.success:
            raise ResourceNotFoundError(resource_id, protocol)
        
        if visited is None:
            visited = set()
        
        ref_key = f"{protocol}://{resource_id}"
        visited.add(ref_key)
        
        resolved_content, _ = self._resolve_references(result.content, visited)
        
        return self.renderer.render(resolved_content)
