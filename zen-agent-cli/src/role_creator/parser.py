"""
DPML Content Parser.

This module provides the DPMLParser class for parsing DPML (Deepractice Prompt
Markup Language) content. It handles:
- Extracting @! references from content
- Parsing XML tag content
- Building structured representations of role documents
"""

import re
from typing import List

from .models import Reference, TagContent, ParsedRole
from .exceptions import ParseError


class DPMLParser:
    """Parser for DPML (Deepractice Prompt Markup Language) content.

    The parser extracts structured information from DPML documents including:
    - XML tags (role, personality, principle, knowledge)
    - @! references with protocol and resource information
    - Direct content within tags

    Example:
        >>> parser = DPMLParser()
        >>> refs = parser.extract_references("@!thought://first-principles")
        >>> refs[0].protocol
        'thought'
    """

    # Regex pattern for extracting @! references
    # Matches: @[!?]?protocol://resource
    # - @ is the reference marker
    # - [!?]? is optional priority (! = required, ? = optional)
    # - protocol is alphanumeric starting with letter
    # - resource is alphanumeric with hyphens, dots, slashes, commas
    REFERENCE_PATTERN = re.compile(
        r'@([!?]?)([a-zA-Z][a-zA-Z0-9_-]*):\/\/([a-zA-Z0-9_\/.,-]+?)(?=[\s\)\],]|$)'
    )

    # Pattern for removing reference lines when extracting direct content
    REFERENCE_LINE_PATTERN = re.compile(
        r'^.*@[!?]?[a-zA-Z][a-zA-Z0-9_-]*:\/\/.*$', re.MULTILINE
    )

    def extract_references(self, content: str) -> List[Reference]:
        """Extract all @! references from content.

        Parses the content and extracts all references matching the pattern
        @[!?]protocol://resource. References are returned sorted by their
        position in the content.

        Args:
            content: The DPML content to parse

        Returns:
            List of Reference objects, sorted by position

        Example:
            >>> parser = DPMLParser()
            >>> refs = parser.extract_references("Load @!thought://test and @?role://nuwa")
            >>> len(refs)
            2
            >>> refs[0].is_required
            True
            >>> refs[1].is_optional
            True
        """
        if not content:
            return []

        references = []
        for match in self.REFERENCE_PATTERN.finditer(content):
            priority = match.group(1)
            protocol = match.group(2)
            resource = match.group(3)

            ref = Reference(
                full_match=match.group(0),
                priority=priority,
                protocol=protocol,
                resource=resource,
                position=match.start(),
            )
            references.append(ref)

        # Sort by position to maintain order
        return sorted(references, key=lambda r: r.position)

    def extract_tag_content(self, dpml_content: str, tag_name: str) -> str:
        """Extract content between opening and closing XML tags.

        Finds the first occurrence of <tag_name>...</tag_name> and returns
        the content between the tags.

        Args:
            dpml_content: The complete DPML document content
            tag_name: The name of the tag to extract (e.g., "personality")

        Returns:
            The content between the tags, or empty string if not found

        Example:
            >>> parser = DPMLParser()
            >>> content = "<personality>Be helpful</personality>"
            >>> parser.extract_tag_content(content, "personality")
            'Be helpful'
        """
        if not dpml_content or not tag_name:
            return ""

        # Case-insensitive match for tag content
        pattern = re.compile(
            rf'<{re.escape(tag_name)}>([\s\S]*?)</{re.escape(tag_name)}>',
            re.IGNORECASE
        )
        match = pattern.search(dpml_content)
        return match.group(1) if match else ""

    def _extract_direct_content(self, content: str) -> str:
        """Extract direct content by removing reference lines.

        Removes all lines containing @! references and cleans up
        excessive whitespace.

        Args:
            content: The content to process

        Returns:
            Content with reference lines removed and whitespace cleaned
        """
        if not content:
            return ""

        # Remove lines containing references
        without_refs = self.REFERENCE_LINE_PATTERN.sub('', content)

        # Clean up multiple consecutive newlines
        cleaned = re.sub(r'\n{3,}', '\n\n', without_refs)

        return cleaned.strip()

    def parse_tag_content(self, content: str, tag_name: str) -> TagContent:
        """Parse content within a specific tag into a TagContent object.

        Analyzes the content to extract references and direct content,
        determining the content type (mixed, references-only, direct-only,
        or empty).

        Args:
            content: The content within the tag
            tag_name: The name of the tag being parsed

        Returns:
            TagContent object with parsed information

        Example:
            >>> parser = DPMLParser()
            >>> tc = parser.parse_tag_content("@!thought://test", "principle")
            >>> tc.content_type
            'references-only'
        """
        if not content or not content.strip():
            return TagContent(
                tag_name=tag_name,
                full_semantics="",
                references=[],
                direct_content="",
            )

        clean_content = content.strip()
        references = self.extract_references(clean_content)
        direct_content = self._extract_direct_content(clean_content)

        return TagContent(
            tag_name=tag_name,
            full_semantics=clean_content,
            references=references,
            direct_content=direct_content,
        )

    def parse_role_document(self, content: str) -> ParsedRole:
        """Parse a complete role document.

        Extracts and parses the personality, principle, and knowledge
        sections from a DPML role document.

        Args:
            content: The complete DPML role document content

        Returns:
            ParsedRole object with parsed sections

        Raises:
            ParseError: If the content contains malformed XML

        Example:
            >>> parser = DPMLParser()
            >>> doc = '''
            ... <personality>Be helpful</personality>
            ... <principle>@!thought://test</principle>
            ... '''
            >>> role = parser.parse_role_document(doc)
            >>> role.personality.direct_content
            'Be helpful'
        """
        if not content:
            return ParsedRole(raw_content="")

        # Validate basic XML structure (check for unclosed tags)
        self._validate_xml_structure(content)

        # Parse each standard tag
        personality_content = self.extract_tag_content(content, "personality")
        principle_content = self.extract_tag_content(content, "principle")
        knowledge_content = self.extract_tag_content(content, "knowledge")

        return ParsedRole(
            personality=self.parse_tag_content(personality_content, "personality")
            if personality_content else None,
            principle=self.parse_tag_content(principle_content, "principle")
            if principle_content else None,
            knowledge=self.parse_tag_content(knowledge_content, "knowledge")
            if knowledge_content else None,
            raw_content=content,
        )

    def _validate_xml_structure(self, content: str) -> None:
        """Validate basic XML structure for common errors.

        Checks for unclosed tags and mismatched tag pairs in the
        standard DPML tags.

        Args:
            content: The content to validate

        Raises:
            ParseError: If malformed XML is detected
        """
        standard_tags = ["personality", "principle", "knowledge", "role"]

        for tag in standard_tags:
            open_pattern = re.compile(rf'<{tag}>', re.IGNORECASE)
            close_pattern = re.compile(rf'</{tag}>', re.IGNORECASE)

            open_count = len(open_pattern.findall(content))
            close_count = len(close_pattern.findall(content))

            if open_count != close_count:
                if open_count > close_count:
                    raise ParseError(f"Unclosed <{tag}> tag")
                else:
                    raise ParseError(f"Unexpected </{tag}> closing tag")
