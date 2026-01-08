"""
Semantic Renderer for DPML content.

This module provides the SemanticRenderer class for converting DPML XML tags
to natural language headers suitable for LLM context injection.
"""

import re
from typing import Dict


class SemanticRenderer:
    """Renders DPML content to semantic natural language format.

    The renderer converts XML tags to emoji-prefixed headers and wraps
    reference content with protocol-specific headers.

    Attributes:
        TAG_MAPPINGS: Mapping of XML tag names to semantic headers
        PROTOCOL_HEADERS: Mapping of protocols to reference headers
        render_mode: Current rendering mode ('semantic' or 'xml')

    Example:
        >>> renderer = SemanticRenderer()
        >>> content = "<exploration>Explore the problem</exploration>"
        >>> renderer.render(content)
        '### 🔍 探索与发现\\nExplore the problem'
    """

    # Tag to header mappings for known DPML tags
    TAG_MAPPINGS: Dict[str, str] = {
        "exploration": "### 🔍 探索与发现",
        "reasoning": "### 💡 逻辑推理",
        "challenge": "### ⚡ 挑战与权衡",
        "plan": "### 📋 实施计划",
        "process": "### 🔄 工作流程",
        "constraint": "### ⚖️ 约束条件",
        "rule": "### 📏 执行规则",
        "guideline": "### 📖 实践指南",
        "criteria": "### ✅ 成功标准",
    }

    # Protocol to header mappings for reference content
    PROTOCOL_HEADERS: Dict[str, str] = {
        "thought": "## ✅ 💭 思维模式",
        "execution": "## ✅ ⚖️ 行为原则",
        "knowledge": "## ✅ 📚 知识体系",
    }

    def __init__(self, render_mode: str = "semantic"):
        """Initialize renderer with mode.

        Args:
            render_mode: Rendering mode - 'semantic' for natural language
                        headers, 'xml' to preserve XML tags (for debugging)
        """
        self.render_mode = render_mode

    def render(self, content: str) -> str:
        """Render DPML content to semantic format.

        Main entry point for rendering. Converts XML tags to semantic
        headers based on the current render mode.

        Args:
            content: The DPML content to render

        Returns:
            Rendered content with semantic headers (or preserved XML
            if render_mode is 'xml')

        Example:
            >>> renderer = SemanticRenderer()
            >>> renderer.render("<rule>Follow the rules</rule>")
            '### 📏 执行规则\\nFollow the rules'
        """
        if not content:
            return ""

        if self.render_mode == "xml":
            return content

        return self.semanticize_content(content)

    def semanticize_content(self, content: str) -> str:
        """Convert XML tags to semantic headers.

        Replaces known DPML XML tags with their corresponding emoji
        headers. Unknown tags are converted to a generic header format
        preserving the tag name.

        Args:
            content: The content containing XML tags

        Returns:
            Content with XML tags replaced by semantic headers

        Example:
            >>> renderer = SemanticRenderer()
            >>> renderer.semanticize_content("<exploration>Test</exploration>")
            '### 🔍 探索与发现\\nTest'
        """
        if not content:
            return ""

        result = content

        # Convert known tags to semantic headers
        for tag_name, header in self.TAG_MAPPINGS.items():
            pattern = re.compile(
                rf'<{re.escape(tag_name)}>([\s\S]*?)</{re.escape(tag_name)}>',
                re.IGNORECASE
            )
            result = pattern.sub(rf'\n{header}\n\1', result)

        # Handle unknown tags - convert to generic header format
        result = self._convert_unknown_tags(result)

        # Clean up excessive newlines
        result = re.sub(r'\n{3,}', '\n\n', result)

        return result.strip()

    def _convert_unknown_tags(self, content: str) -> str:
        """Convert unknown XML tags to generic header format.

        For any XML tag not in TAG_MAPPINGS, converts it to a header
        using the tag name (capitalized).

        Args:
            content: Content potentially containing unknown tags

        Returns:
            Content with unknown tags converted to headers
        """
        # Pattern to match any XML tag pair
        unknown_tag_pattern = re.compile(
            r'<([a-zA-Z][a-zA-Z0-9_-]*)>([\s\S]*?)</\1>',
            re.IGNORECASE
        )

        def replace_unknown_tag(match):
            tag_name = match.group(1).lower()
            inner_content = match.group(2)

            # Skip if this is a known tag (already processed)
            if tag_name in self.TAG_MAPPINGS:
                return match.group(0)

            # Convert unknown tag to header format
            header = f"### 📎 {tag_name.capitalize()}"
            return f"\n{header}\n{inner_content}"

        return unknown_tag_pattern.sub(replace_unknown_tag, content)

    def wrap_reference_content(self, protocol: str, resource: str, content: str) -> str:
        """Wrap loaded reference content with semantic header.

        Adds a protocol-specific header to reference content and
        semanticizes the inner content.

        Args:
            protocol: The protocol type (thought, execution, knowledge)
            resource: The resource identifier
            content: The loaded content to wrap

        Returns:
            Content wrapped with appropriate semantic header

        Example:
            >>> renderer = SemanticRenderer()
            >>> renderer.wrap_reference_content("thought", "first-principles", "Think deeply")
            '## ✅ 💭 思维模式：first-principles\\nThink deeply'
        """
        if self.render_mode == "xml":
            return f'<reference protocol="{protocol}" resource="{resource}">\n{content}\n</reference>'

        # Get protocol-specific header or use generic
        base_header = self.PROTOCOL_HEADERS.get(
            protocol,
            "## ✅ 📎 引用"
        )
        header = f"{base_header}：{resource}"

        # Semanticize the inner content
        semantic_content = self.semanticize_content(content)

        return f"\n{header}\n{semantic_content}"
