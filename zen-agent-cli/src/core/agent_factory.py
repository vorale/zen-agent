"""Agent factory for zen-agent-cli.

This module provides the AgentFactory class for creating and configuring
Strands agents. Extracted from cli.py to enable reuse by both the CLI
and the HTTP server.
"""

import time
from pathlib import Path
from typing import Any, Callable

from strands import Agent
from strands.session.file_session_manager import FileSessionManager

from src.fallback_model import FallbackModel


class AgentFactory:
    """Factory for creating and configuring Strands agents.
    
    This class encapsulates the logic for creating agents with the proper
    model configuration, tools, hooks, and session management.
    
    Attributes:
        config: The configuration dictionary.
        workspace_dir: The workspace directory path.
        session_id: The current session ID.
    
    Example:
        >>> factory = AgentFactory(config, Path('/workspace'))
        >>> agent = await factory.create_agent()
    """
    
    def __init__(
        self,
        config: dict[str, Any],
        workspace_dir: Path | str,
        session_id: str | None = None,
    ):
        """Initialize the agent factory.
        
        Args:
            config: Configuration dictionary with model, tools, and other settings.
            workspace_dir: Path to the workspace directory.
            session_id: Optional session ID. If not provided, a new one is generated.
        """
        self.config = config
        self.workspace_dir = Path(workspace_dir) if isinstance(workspace_dir, str) else workspace_dir
        self.session_id = session_id or str(int(time.time() * 1000))
        
        # Lazily initialized components
        self._model: FallbackModel | None = None
        self._session_manager: FileSessionManager | None = None
        self._tools: list[Callable] | None = None
    
    @property
    def model(self) -> FallbackModel:
        """Get or create the model instance."""
        if self._model is None:
            model_config = self.config.get('model', {})
            self._model = FallbackModel(
                primary_config=model_config,
                fallback_config=model_config.get('fallback')
            )
        return self._model
    
    @property
    def session_manager(self) -> FileSessionManager | None:
        """Get or create the session manager instance."""
        if self._session_manager is None:
            session_config = self.config.get('session', {})
            if session_config.get('enabled', True):
                storage_path = session_config.get('storage_path', '.sessions')
                sessions_dir = self.workspace_dir / storage_path
                sessions_dir.mkdir(parents=True, exist_ok=True)
                self._session_manager = FileSessionManager(
                    session_id=self.session_id,
                    storage_dir=str(sessions_dir)
                )
        return self._session_manager
    
    def _create_file_tools(self) -> list[Callable]:
        """Create workspace-bound file tools."""
        from strands import tool
        from src.tools.file_tools import read_file, write_file, edit_file, list_directory
        
        workspace_str = str(self.workspace_dir)
        
        @tool
        def workspace_read_file(path: str, offset: int = 0, limit: int = 2000) -> str:
            """Read content from a file in the workspace."""
            return read_file(path, workspace_str, offset, limit)
        
        @tool
        def workspace_write_file(path: str, content: str) -> str:
            """Write content to a file in the workspace."""
            return write_file(path, content, workspace_str)
        
        @tool
        def workspace_edit_file(
            path: str,
            old_str: str,
            new_str: str,
            replace_all: bool = False,
            show_diff: bool = True
        ) -> str:
            """Edit a file by replacing text."""
            return edit_file(path, old_str, new_str, workspace_str, replace_all, show_diff)
        
        @tool
        def workspace_list_directory(path: str = ".") -> str:
            """List contents of a directory in the workspace."""
            return list_directory(path, workspace_str)
        
        return [workspace_read_file, workspace_write_file, workspace_edit_file, workspace_list_directory]
    
    def _create_search_tools(self) -> tuple[list[Callable], str]:
        """Create search tools based on configuration.
        
        Returns:
            Tuple of (tools list, search guidance string for system prompt).
        """
        import shutil
        
        tools_config = self.config.get('tools', {})
        search_mode = tools_config.get('search_mode', 'vgrep')
        
        # Check if vgrep is available
        if search_mode == 'vgrep' and not shutil.which('vgrep'):
            search_mode = 'ripgrep'
        
        tools = []
        guidance = ""
        
        if search_mode == 'vgrep':
            from src.tools.vgrep_tool import semantic_search
            tools.append(semantic_search)
            guidance = self._get_vgrep_guidance()
        else:
            from src.tools.ripgrep_tool import ripgrep_search, ripgrep_files
            tools.extend([ripgrep_search, ripgrep_files])
            guidance = self._get_ripgrep_guidance()
        
        return tools, guidance
    
    def _get_vgrep_guidance(self) -> str:
        """Get system prompt guidance for vgrep search."""
        return """#### Semantic Search with vgrep

Use vgrep for **fuzzy semantic search** with relevance scoring:

**When to use `semantic_search()`:**
- Finding files by name: "ReminderSettings.js", "config.yaml"
- Finding code by concept: "error handling", "database connection"
- Fuzzy matching: Finds similar names and related content
- Cross-file search: Searches entire workspace with relevance scores
- Filter by file type: Use `file_pattern` to narrow results"""
    
    def _get_ripgrep_guidance(self) -> str:
        """Get system prompt guidance for ripgrep search."""
        return r"""#### Fast Text Search with ripgrep

Use ripgrep for **exact pattern matching** - extremely fast for finding specific text:

**When to use `ripgrep_search()`:**
- Exact text: "TODO", "FIXME", "XXX", "HACK"
- Imports/dependencies: "import pandas", "require('express')"
- Configuration: "API_KEY", "DATABASE_URL", "SECRET"
- Function calls: "\.execute\(", "\.query\("
- Error messages: Specific error strings
- Regex patterns: Complex text patterns"""
    
    async def _load_mcp_tools(self) -> tuple[list[Callable], str]:
        """Load MCP tools if enabled.
        
        Returns:
            Tuple of (tools list, MCP tools description for system prompt).
        """
        tools_config = self.config.get('tools', {})
        
        if not tools_config.get('enable_mcp', False):
            return [], ""
        
        from src.tools.mcp_tools import load_mcp_servers, call_mcp_tool, get_mcp_tools_description
        
        # Check multiple locations for mcp.json
        mcp_config_path = tools_config.get('mcp_config_path')
        if not mcp_config_path or not Path(mcp_config_path).exists():
            for location in [
                Path.cwd() / 'mcp.json',
                Path.home() / 'mcp.json',
                Path(__file__).parent.parent / 'config' / 'mcp.json'
            ]:
                if location.exists():
                    mcp_config_path = str(location)
                    break
        
        if mcp_config_path and Path(mcp_config_path).exists():
            loaded_servers = await load_mcp_servers(mcp_config_path)
            if loaded_servers:
                return [call_mcp_tool], get_mcp_tools_description()
        
        return [], ""
    
    async def _load_subagent_tools(
        self,
        tools_config: dict[str, Any],
        current_tools: list[Callable],
    ) -> list[Callable]:
        """Load dynamic subagent tools if enabled.
        
        Args:
            tools_config: Tools configuration dictionary.
            current_tools: List of tools already loaded (for subagent access).
        
        Returns:
            List of subagent tool functions.
        """
        if not tools_config.get('enable_subagents', True):
            return []
        
        from src.tools.subagent_tool import (
            initialize_subagent_system,
            create_subagent,
            run_subagent,
            run_subagent_sync,
            run_subagent_async,
            list_subagents,
            get_subagent_status,
            get_async_tasks_status,
            get_subagent_role,
        )
        
        async_default = tools_config.get('subagent_async_default', True)
        
        # Initialize subagent system with current tools (excluding subagent tools)
        initialize_subagent_system(
            self.model,
            str(self.workspace_dir),
            self.session_id,
            async_default,
            tools=current_tools,
        )
        
        return [
            create_subagent,
            run_subagent,
            run_subagent_sync,
            run_subagent_async,
            list_subagents,
            get_subagent_status,
            get_async_tasks_status,
            get_subagent_role,
        ]
    
    def _load_system_prompt(self, search_guidance: str, mcp_tools_desc: str) -> str:
        """Load and configure the system prompt.
        
        Args:
            search_guidance: Search tool guidance to inject.
            mcp_tools_desc: MCP tools description to inject.
        
        Returns:
            The configured system prompt string.
        """
        agent_config = self.config.get('agent', {})
        prompt_path = Path(agent_config.get('system_prompt_path', 'system_prompt.md'))
        
        if not prompt_path.is_absolute():
            prompt_path = Path(__file__).parent.parent / "config" / prompt_path
        
        if prompt_path.exists():
            system_prompt = prompt_path.read_text(encoding="utf-8")
        else:
            system_prompt = "You are a helpful AI assistant."
        
        # Inject dynamic content
        system_prompt = system_prompt.replace("{SKILLS_METADATA}", "")
        system_prompt = system_prompt.replace("{SEARCH_TOOL_GUIDANCE}", search_guidance)
        system_prompt = system_prompt.replace("{MCP_TOOLS}", mcp_tools_desc)
        
        # Add workspace context
        system_prompt += f"\n\n## Current Workspace\nWorking directory: `{self.workspace_dir.absolute()}`"
        
        return system_prompt
    
    async def create_agent(
        self,
        tools: list[Callable] | None = None,
        hooks: list | None = None,
        system_prompt: str | None = None,
        callback_handler: Any | None = None,
    ) -> Agent:
        """Create and configure a Strands agent.
        
        Args:
            tools: Optional list of tools to use. If not provided, tools are
                  loaded based on configuration.
            hooks: Optional list of hooks to use.
            system_prompt: Optional custom system prompt.
            callback_handler: Optional callback handler. Pass None to disable
                  default printing behavior (useful for server mode).
        
        Returns:
            A configured Strands Agent instance.
        """
        # Collect tools if not provided
        if tools is None:
            tools = []
            tools_config = self.config.get('tools', {})
            
            # File tools
            if tools_config.get('enable_file_tools', True):
                tools.extend(self._create_file_tools())
            
            # Search tools
            search_tools, search_guidance = self._create_search_tools()
            tools.extend(search_tools)
            
            # Bash tool
            if tools_config.get('enable_bash', True):
                from src.tools.bash_tool import bash
                tools.append(bash)
            
            # MCP tools
            mcp_tools, mcp_desc = await self._load_mcp_tools()
            tools.extend(mcp_tools)
            
            # Dynamic subagent tools
            subagent_tools = await self._load_subagent_tools(tools_config, tools)
            tools.extend(subagent_tools)
        else:
            search_guidance = ""
            mcp_desc = ""
        
        # Load system prompt if not provided
        if system_prompt is None:
            system_prompt = self._load_system_prompt(search_guidance, mcp_desc)
        
        # Create the agent
        # Pass callback_handler=None to disable default PrintingCallbackHandler
        # which prints to stdout (not suitable for server mode)
        agent = Agent(
            model=self.model,
            tools=tools,
            system_prompt=system_prompt,
            callback_handler=callback_handler,
            hooks=hooks or [],
            session_manager=self.session_manager
        )
        
        # Note: Don't clear messages here - the caller (prompt.py) will load
        # session history into agent.messages for conversation continuity
        
        return agent
    
    def create_model(self) -> FallbackModel:
        """Create a new model instance based on configuration.
        
        Returns:
            A configured FallbackModel instance.
        """
        model_config = self.config.get('model', {})
        return FallbackModel(
            primary_config=model_config,
            fallback_config=model_config.get('fallback')
        )
