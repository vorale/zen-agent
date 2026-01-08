"""Tool Logger Hook - Logs tool inputs and outputs"""

import json
from typing import Any
from strands.hooks import HookProvider, BeforeToolCallEvent, AfterToolCallEvent


class ToolLoggerHook(HookProvider):
    """Hook to log tool calls with inputs and outputs"""

    def __init__(self, verbosity: str = "name"):
        self.verbosity = verbosity  # "off", "name", "full", "debug"
        self.tool_count = 0

        # ANSI Colors
        self.CYAN = "\033[36m"
        self.DIM = "\033[2m"
        self.RESET = "\033[0m"
        self.GREEN = "\033[32m"
        self.YELLOW = "\033[33m"
        self.RED = "\033[31m"

    def register_hooks(self, registry):
        """Register hooks with the registry"""
        registry.add_callback(BeforeToolCallEvent, self.on_before_tool_call)
        registry.add_callback(AfterToolCallEvent, self.on_after_tool_call)

    def set_verbosity(self, level: str):
        """Set verbosity level"""
        if level in ["off", "name", "full", "debug"]:
            self.verbosity = level

    def reset_count(self):
        """Reset tool count for new conversation turn"""
        self.tool_count = 0

    def _truncate(self, s: str, max_len: int = 500) -> str:
        """Truncate string with ellipsis"""
        if len(s) > max_len:
            return s[:max_len] + "..."
        return s

    def _format_input(self, tool_input: dict) -> str:
        """Format tool input for display"""
        if not tool_input:
            return "{}"
        try:
            formatted = json.dumps(tool_input, indent=2, ensure_ascii=False)
            return self._truncate(formatted, 800)
        except Exception:
            return self._truncate(str(tool_input), 800)

    def _format_output(self, result: Any) -> str:
        """Format tool output for display"""
        if result is None:
            return "(no result)"
        # Handle ToolResult object
        if hasattr(result, 'content'):
            result_content = result.content
            if isinstance(result_content, list):
                # Extract text from content blocks
                texts = []
                for block in result_content:
                    if hasattr(block, 'text'):
                        texts.append(block.text)
                    elif isinstance(block, dict) and 'text' in block:
                        texts.append(block['text'])
                    else:
                        texts.append(str(block))
                result_str = '\n'.join(texts)
            else:
                result_str = str(result_content)
        else:
            result_str = str(result)
        return self._truncate(result_str, 800)

    def on_before_tool_call(self, event: BeforeToolCallEvent):
        """Called before a tool is executed"""
        if self.verbosity == "off":
            return

        self.tool_count += 1

        # Debug mode - print raw event structure
        if self.verbosity == "debug":
            print(f"\n{self.RED}━━━ DEBUG Tool #{self.tool_count} ━━━{self.RESET}")
            print(f"  event type: {type(event)}")
            print(f"  tool_use type: {type(event.tool_use)}")
            print(f"  tool_use: {event.tool_use}")
            print(f"  tool_use.__dict__: {getattr(event.tool_use, '__dict__', 'N/A')}")
            print(f"  selected_tool: {event.selected_tool}")
            print(f"  selected_tool type: {type(event.selected_tool)}")
            if event.selected_tool:
                print(f"  selected_tool.__name__: {getattr(event.selected_tool, '__name__', 'N/A')}")
            return

        # Get tool info from event
        tool_use = event.tool_use
        tool_name = getattr(tool_use, 'name', None) or "unknown"
        tool_input = getattr(tool_use, 'input', None) or {}

        # Fallback to selected_tool if name is still unknown
        if tool_name == "unknown" and event.selected_tool:
            tool_name = getattr(event.selected_tool, '__name__', None) or \
                        getattr(event.selected_tool, 'name', None) or "unknown"

        if self.verbosity == "name":
            print(f"\n{self.DIM}Tool #{self.tool_count}: {tool_name}{self.RESET}")
        elif self.verbosity == "full":
            print(f"\n{self.CYAN}━━━ Tool #{self.tool_count}: {tool_name} ━━━{self.RESET}")
            print(f"{self.DIM}Input:{self.RESET}")
            input_str = self._format_input(tool_input)
            for line in input_str.split('\n'):
                print(f"  {self.GREEN}{line}{self.RESET}")

    def on_after_tool_call(self, event: AfterToolCallEvent):
        """Called after a tool is executed"""
        if self.verbosity != "full":
            return

        result = event.result

        print(f"{self.DIM}Output:{self.RESET}")
        result_str = self._format_output(result)
        lines = result_str.split('\n')
        for line in lines[:15]:  # Max 15 lines
            print(f"  {self.YELLOW}{line}{self.RESET}")
        if len(lines) > 15:
            print(f"  {self.DIM}... ({len(lines) - 15} more lines){self.RESET}")
        print(f"{self.CYAN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━{self.RESET}")
