"""
Data models for Role Creator.

This module defines the core data structures used throughout the role creator:
- Reference: Represents @! references in DPML content
- TagContent: Parsed content of a DPML tag
- ParsedRole: Complete parsed role document
- ResourceInfo: Information about a discovered resource
- LoadResult: Result of loading a resource
- LoadedRole: A fully loaded and rendered role
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional


@dataclass
class Reference:
    """Represents a @! reference in DPML content.
    
    Attributes:
        full_match: The complete reference string (e.g., "@!thought://first-principles")
        priority: The priority marker ("!" for required, "?" for optional, "" for default)
        protocol: The protocol name (e.g., "thought", "role", "execution", "knowledge")
        resource: The resource identifier (e.g., "first-principles")
        position: Position in the original content where this reference was found
        is_required: True if priority == "!"
        is_optional: True if priority == "?"
    """
    full_match: str
    priority: str
    protocol: str
    resource: str
    position: int
    is_required: bool = field(default=False)
    is_optional: bool = field(default=False)
    
    def __post_init__(self):
        """Set is_required and is_optional based on priority."""
        self.is_required = self.priority == "!"
        self.is_optional = self.priority == "?"


@dataclass
class TagContent:
    """Parsed content of a DPML tag.
    
    Attributes:
        tag_name: Name of the XML tag (e.g., "personality", "principle")
        full_semantics: Original content within the tag
        references: List of extracted references
        direct_content: Content with references removed
        content_type: Type of content ("mixed", "references-only", "direct-only", "empty")
    """
    tag_name: str
    full_semantics: str
    references: List[Reference] = field(default_factory=list)
    direct_content: str = ""
    content_type: str = "empty"
    
    def __post_init__(self):
        """Determine content_type based on references and direct_content."""
        has_refs = len(self.references) > 0
        has_direct = bool(self.direct_content.strip())
        
        if has_refs and has_direct:
            self.content_type = "mixed"
        elif has_refs:
            self.content_type = "references-only"
        elif has_direct:
            self.content_type = "direct-only"
        else:
            self.content_type = "empty"


@dataclass
class ParsedRole:
    """Complete parsed role document.
    
    Attributes:
        personality: Parsed content of the <personality> tag, if present
        principle: Parsed content of the <principle> tag, if present
        knowledge: Parsed content of the <knowledge> tag, if present
        raw_content: The original unparsed content
    """
    personality: Optional[TagContent] = None
    principle: Optional[TagContent] = None
    knowledge: Optional[TagContent] = None
    raw_content: str = ""


@dataclass
class ResourceInfo:
    """Information about a discovered resource.
    
    Attributes:
        id: Unique identifier for the resource
        protocol: The protocol type (e.g., "role", "thought")
        path: File system path to the resource
        source: Source level ("package", "project", or "user")
    """
    id: str
    protocol: str
    path: Path
    source: str  # "package", "project", "user"


@dataclass
class LoadResult:
    """Result of loading a resource.
    
    Attributes:
        success: Whether the load operation succeeded
        content: The loaded content if successful
        error: Error message if unsuccessful
        resource_id: The ID of the resource that was loaded
    """
    success: bool
    content: Optional[str] = None
    error: Optional[str] = None
    resource_id: Optional[str] = None


@dataclass
class LoadedRole:
    """A fully loaded and rendered role.
    
    Attributes:
        role_id: The identifier of the loaded role
        content: Final merged content with all references resolved
        references_loaded: Count of resolved references
    """
    role_id: str
    content: str
    references_loaded: int = 0
