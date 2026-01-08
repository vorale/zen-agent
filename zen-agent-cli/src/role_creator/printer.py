"""
DPML Printer.

This module provides the DPMLPrinter class for serializing role structures
back to DPML format. It handles:
- Printing single tags with their content
- Printing complete role documents
- Preserving reference syntax in output
"""

from .models import TagContent, ParsedRole, Reference


class DPMLPrinter:
    """Serializes role structures to DPML format.

    The printer converts ParsedRole and TagContent objects back to valid
    DPML strings, preserving the original structure and references.

    Example:
        >>> from role_creator.models import TagContent, ParsedRole
        >>> printer = DPMLPrinter()
        >>> tag = TagContent(tag_name="personality", full_semantics="Be helpful")
        >>> printer.print_tag("personality", tag)
        '<personality>\\nBe helpful\\n</personality>'
    """

    def print_tag(self, tag_name: str, content: TagContent) -> str:
        """Print a single tag with its content.

        Serializes a TagContent object to a DPML tag string with proper
        formatting.

        Args:
            tag_name: The name of the XML tag to create
            content: The TagContent object to serialize

        Returns:
            A formatted DPML tag string

        Example:
            >>> printer = DPMLPrinter()
            >>> tag = TagContent(tag_name="principle", full_semantics="@!thought://test")
            >>> printer.print_tag("principle", tag)
            '<principle>\\n@!thought://test\\n</principle>'
        """
        if content is None:
            return ""

        inner_content = content.full_semantics
        if not inner_content:
            return f"<{tag_name}>\n</{tag_name}>"

        return f"<{tag_name}>\n{inner_content}\n</{tag_name}>"

    def print_role(self, role: ParsedRole) -> str:
        """Convert a ParsedRole back to DPML string.

        Serializes a complete ParsedRole object to a valid DPML document
        string, including all present sections (personality, principle,
        knowledge).

        Args:
            role: The ParsedRole object to serialize

        Returns:
            A complete DPML document string

        Example:
            >>> from role_creator.models import TagContent, ParsedRole
            >>> printer = DPMLPrinter()
            >>> role = ParsedRole(
            ...     personality=TagContent(tag_name="personality", full_semantics="Be helpful"),
            ...     principle=TagContent(tag_name="principle", full_semantics="@!thought://test")
            ... )
            >>> print(printer.print_role(role))
            <personality>
            Be helpful
            </personality>
            <BLANKLINE>
            <principle>
            @!thought://test
            </principle>
        """
        if role is None:
            return ""

        parts = []

        # Print each section if present
        if role.personality is not None:
            parts.append(self.print_tag("personality", role.personality))

        if role.principle is not None:
            parts.append(self.print_tag("principle", role.principle))

        if role.knowledge is not None:
            parts.append(self.print_tag("knowledge", role.knowledge))

        return "\n\n".join(parts)

    def format_reference(self, ref: Reference) -> str:
        """Format a Reference object back to its string representation.

        Converts a Reference object to the @[!?]protocol://resource format.

        Args:
            ref: The Reference object to format

        Returns:
            The formatted reference string

        Example:
            >>> from role_creator.models import Reference
            >>> printer = DPMLPrinter()
            >>> ref = Reference(
            ...     full_match="@!thought://test",
            ...     priority="!",
            ...     protocol="thought",
            ...     resource="test",
            ...     position=0
            ... )
            >>> printer.format_reference(ref)
            '@!thought://test'
        """
        return f"@{ref.priority}{ref.protocol}://{ref.resource}"
