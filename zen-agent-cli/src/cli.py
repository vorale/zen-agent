"""Zen Agent CLI - Friendly interactive interface"""

import asyncio
import os
import time
from pathlib import Path
from typing import Optional
import yaml

# Set boto3 timeouts via environment variables
os.environ.setdefault('AWS_DEFAULT_READ_TIMEOUT', '300')  # 5 minutes
os.environ.setdefault('AWS_DEFAULT_CONNECT_TIMEOUT', '60')  # 1 minute

from prompt_toolkit import PromptSession
from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.styles import Style

from strands import Agent
from strands.models import BedrockModel
from strands.session.file_session_manager import FileSessionManager

from src.hooks.context_optimizer import ContextOptimizerHook
from src.hooks.smart_context_optimizer import SmartContextOptimizerHook
from src.hooks.tool_logger_hook import ToolLoggerHook
from src.fallback_model import FallbackModel
from src.context_tracker import ContextTracker
from src.tools.file_tools import read_file, write_file, edit_file, list_directory
from src.tools.bash_tool import bash
from src.tools.skill_tools import get_skill, initialize_skills
from src.tools.ripgrep_tool import ripgrep_search, ripgrep_files
from src.tools.vgrep_tool import semantic_search
from src.plan_mode import run_plan_mode, PlanModeConfig


# Global debug mode flag
DEBUG_MODE = True

# Tool output verbosity: "off", "name", "full"
TOOL_VERBOSITY = "name"


# ANSI Colors
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    CYAN = "\033[36m"
    BRIGHT_CYAN = "\033[96m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"


def print_banner():
    """Print welcome banner"""
    print()
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}╔══════════════════════════════════════════════════════════╗{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}║{Colors.RESET}  {Colors.BOLD}🔬 Zen Agent - AI Coding & Deep Research{Colors.RESET}                {Colors.BOLD}{Colors.BRIGHT_CYAN}║{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}╚══════════════════════════════════════════════════════════╝{Colors.RESET}")
    print()


def print_help():
    """Print help information"""
    print(f"""
{Colors.BOLD}{Colors.BRIGHT_YELLOW}Available Commands:{Colors.RESET}
  {Colors.GREEN}/help{Colors.RESET}      - Show this help message
  {Colors.GREEN}/clear{Colors.RESET}     - Clear conversation history
  {Colors.GREEN}/stats{Colors.RESET}     - Show session statistics
  {Colors.GREEN}/plan{Colors.RESET}      - Enter plan mode for vague requests (30s timed prompts)
  {Colors.GREEN}/plan-config{Colors.RESET} - Configure plan mode (timeout, auto-detect)
  {Colors.GREEN}/subagents{Colors.RESET} - Show dynamic sub-agent status
  {Colors.GREEN}/subagent-mode{Colors.RESET} - Toggle subagent async/sync mode
  {Colors.GREEN}/preconf{Colors.RESET}   - Show pre-configured subagents
  {Colors.GREEN}/load{Colors.RESET}      - Load a previous session
  {Colors.GREEN}/sessions{Colors.RESET}  - List all sessions
  {Colors.GREEN}/model{Colors.RESET}     - Switch model (sonnet4, sonnet4.5, haiku4.5)
  {Colors.GREEN}/compact{Colors.RESET}   - Manually compact conversation history
  {Colors.GREEN}/context-snapshot{Colors.RESET} - Save current context to context_<sessionid>.json
  {Colors.GREEN}/optimizer{Colors.RESET} - Show/switch context optimizer (smart, summarization)
  {Colors.GREEN}/nag{Colors.RESET}       - Set verbosity level (low, normal, high)
  {Colors.GREEN}/tools{Colors.RESET}     - Set tool output verbosity (off, name, full)
  {Colors.GREEN}/mcp{Colors.RESET}       - Show registered MCP servers and tools
  {Colors.GREEN}/exit{Colors.RESET}      - Exit program

{Colors.BOLD}{Colors.BRIGHT_YELLOW}Keyboard Shortcuts:{Colors.RESET}
  {Colors.CYAN}Ctrl+C{Colors.RESET}     - Interrupt current response (stays in agent)
  {Colors.CYAN}Ctrl+U{Colors.RESET}     - Clear current input
  {Colors.CYAN}Ctrl+L{Colors.RESET}     - Clear screen
  {Colors.CYAN}Ctrl+J{Colors.RESET}     - Insert newline
  {Colors.CYAN}↑/↓{Colors.RESET}        - Browse history

{Colors.BOLD}{Colors.BRIGHT_YELLOW}Plan Mode:{Colors.RESET}
  Use {Colors.GREEN}/plan <request>{Colors.RESET} to enter interactive clarification mode.
  Each question has a 30-second timeout - first option auto-selects if no response.
  Example: {Colors.CYAN}/plan build me a todo app{Colors.RESET}

{Colors.BOLD}{Colors.BRIGHT_YELLOW}Usage:{Colors.RESET}
  - Ask coding questions or request deep research
  - Agent has access to file operations, bash, and specialized skills
  - Context is automatically optimized for long conversations
""")


def load_config(config_path: Path) -> dict:
    """Load configuration from YAML"""
    if not config_path.exists():
        raise FileNotFoundError(f"Config not found: {config_path}")
    
    with open(config_path) as f:
        return yaml.safe_load(f)


async def create_agent(config: dict, workspace_dir: Path):
    """Create and configure Research Agent"""
    
    # Initialize model with fallback
    model_config = config['model']
    model = FallbackModel(
        primary_config=model_config,
        fallback_config=model_config.get('fallback')
    )
    
    # Create unified session ID for all components
    session_id = str(int(time.time() * 1000))
    
    # Initialize session manager
    session_manager = None
    if config['session'].get('enabled'):
        session_manager = FileSessionManager(
            session_id=session_id,
            storage_dir=str(workspace_dir / ".sessions")
        )
        print(f"{Colors.GREEN}✅ File session manager enabled{Colors.RESET}")
    
    # Initialize tools
    tools = []
    
    # Search tool selection (vgrep or ripgrep, not both)
    search_mode = config['tools'].get('search_mode', 'vgrep')  # Default to vgrep
    
    # Check if vgrep is available
    if search_mode == 'vgrep':
        import shutil
        if not shutil.which('vgrep'):
            print(f"{Colors.YELLOW}⚠️  vgrep not found, falling back to ripgrep{Colors.RESET}")
            search_mode = 'ripgrep'
    
    search_tool_guidance = ""
    
    if search_mode == 'vgrep':
        tools.append(semantic_search)
        print(f"{Colors.GREEN}✅ Loaded vgrep semantic search tool{Colors.RESET}")
        search_tool_guidance = """#### Semantic Search with vgrep

Use vgrep for **fuzzy semantic search** with relevance scoring (falls back to ripgrep if unavailable):

**When to use `semantic_search()`:**
- Finding files by name: "ReminderSettings.js", "config.yaml"
- Finding code by concept: "error handling", "database connection"
- Fuzzy matching: Finds similar names and related content
- Cross-file search: Searches entire workspace with relevance scores
- Filter by file type: Use `file_pattern` to narrow results
- Returns file:line-range format with percentage scores

**Examples:**
```
User: "Find ReminderSettings file"
→ Use: semantic_search("ReminderSettings.js")

User: "Find error handling code"
→ Use: semantic_search("error handling")

User: "Search for database connection logic"
→ Use: semantic_search("database connection", workspace_dir="src/")

User: "Find authentication code in Python files"
→ Use: semantic_search("authentication", file_pattern="*.py")

User: "Search for config loading in TypeScript"
→ Use: semantic_search("config loader", file_pattern="*.ts")

User: "Find test utilities"
→ Use: semantic_search("test utilities", file_pattern="test_*.py")
```

**File Pattern Filtering (`-p` flag):**
- Use `file_pattern` parameter to filter results by file name regex
- Examples: "*.py", "*.ts", "*.js", "test_*.py", "*.yaml"
- Helps narrow down results to specific file types or naming patterns

**Output Format:**
```
filename.ext:line-range
  text (score%)
  <snippet preview>
```

**Vgrep output format:**
- File path and line range (e.g., "ReminderSettings.js:181-200")
- Match type (text, code, etc.)
- Relevance score (e.g., "50.3%")
- Context preview

**Fallback behavior:**
- If vgrep not installed, automatically uses ripgrep
- Seamless fallback, no user intervention needed"""
    else:  # ripgrep mode
        tools.extend([ripgrep_search, ripgrep_files])
        print(f"{Colors.GREEN}✅ Loaded ripgrep search tools{Colors.RESET}")
        search_tool_guidance = r"""#### Fast Text Search with ripgrep

Use ripgrep for **exact pattern matching** - extremely fast for finding specific text:

**When to use `ripgrep_search()`:**
- Exact text: "TODO", "FIXME", "XXX", "HACK"
- Imports/dependencies: "import pandas", "require('express')"
- Configuration: "API_KEY", "DATABASE_URL", "SECRET"
- Function calls: "\.execute\(", "\.query\("
- Error messages: Specific error strings
- Regex patterns: Complex text patterns

**When to use `ripgrep_files()`:**
- Find files by name: "config", "test_", "README"
- Locate specific file types: "*.yaml", "*.json"
- File pattern matching: "test_.*\.py"

**IMPORTANT - Avoid Redundant Searches:**
- **DO NOT** run bash grep/find after using ripgrep tools
- Ripgrep results are complete and comprehensive
- Running additional searches wastes time and tokens
- Trust ripgrep output - it's already thorough

**Examples:**
```
User: "Find all TODO comments"
→ Use: ripgrep_search("TODO")
→ DO NOT follow with: bash("grep -r TODO .")

User: "Where do we import requests?"
→ Use: ripgrep_search("import.*requests", file_type="py")
→ DO NOT follow with: bash("find . -name '*.py' -exec grep 'import requests' {} +")

User: "Find all test files"
→ Use: ripgrep_files("test_", file_type="py")
→ DO NOT follow with: bash("find . -name 'test_*.py'")

User: "Search for API_KEY in config files"
→ Use: ripgrep_search("API_KEY", path="config/", case_sensitive=True)
→ DO NOT follow with additional grep commands
```"""
    
    if config['tools'].get('enable_file_tools'):
        # Create workspace-bound file tools using wrapper functions
        from strands import tool
        
        @tool
        def workspace_read_file(path: str, offset: int = 0, limit: int = 2000) -> str:
            return read_file(path, str(workspace_dir), offset, limit)
        
        @tool 
        def workspace_write_file(path: str, content: str) -> str:
            return write_file(path, content, str(workspace_dir))
        
        @tool
        def workspace_edit_file(path: str, old_str: str, new_str: str, replace_all: bool = False, show_diff: bool = True) -> str:
            return edit_file(path, old_str, new_str, str(workspace_dir), replace_all, show_diff)
        
        @tool
        def workspace_list_directory(path: str = ".") -> str:
            return list_directory(path, str(workspace_dir))
        
        tools.extend([workspace_read_file, workspace_write_file, workspace_edit_file, workspace_list_directory])
        print(f"{Colors.GREEN}✅ Loaded file tools{Colors.RESET}")
    
    if config['tools'].get('enable_bash'):
        tools.append(bash)
        print(f"{Colors.GREEN}✅ Loaded bash tool{Colors.RESET}")
    
    # Load MCP servers
    mcp_tools_desc = ""
    if config['tools'].get('enable_mcp'):
        from src.tools.mcp_tools import load_mcp_servers, call_mcp_tool, get_mcp_tools_description
        
        # Check multiple locations for mcp.json
        mcp_config_path = config['tools'].get('mcp_config_path')
        if not mcp_config_path or not Path(mcp_config_path).exists():
            # Try current directory, home directory, then config directory
            for location in [Path.cwd() / 'mcp.json', Path.home() / 'mcp.json', Path(__file__).parent / 'config' / 'mcp.json']:
                if location.exists():
                    mcp_config_path = str(location)
                    break
        
        if mcp_config_path and Path(mcp_config_path).exists():
            loaded_servers = await load_mcp_servers(mcp_config_path)
            
            if loaded_servers:
                tools.append(call_mcp_tool)
                mcp_tools_desc = get_mcp_tools_description()
                print(f"{Colors.GREEN}✅ Loaded MCP servers: {', '.join(loaded_servers)}{Colors.RESET}")
        else:
            # Skip warning if MCP is not enabled or no config found
            pass
    
    # Initialize dynamic sub-agents (tools will be set later after all tools are collected)
    subagent_tools = []
    if config['tools'].get('enable_subagents', True):  # Default enabled
        from src.tools.subagent_tool import initialize_subagent_system, create_subagent, run_subagent, run_subagent_sync, run_subagent_async, list_subagents, get_subagent_status, get_async_tasks_status, get_subagent_role
        async_default = config['tools'].get('subagent_async_default', True)
        # Initialize without tools first, will update later
        initialize_subagent_system(model, str(workspace_dir), session_id, async_default, tools=None)
        subagent_tools = [create_subagent, run_subagent, run_subagent_sync, run_subagent_async, list_subagents, get_subagent_status, get_async_tasks_status, get_subagent_role]
        tools.extend(subagent_tools)
        print(f"{Colors.GREEN}✅ Loaded dynamic sub-agent system (async={'on' if async_default else 'off'}){Colors.RESET}")
    
    # Initialize pre-configured subagents
    preconf_subagent_tools = []
    if config['tools'].get('enable_subagents', True):  # Use same flag as dynamic subagents
        from src.tools.preconfigured_subagent_tool import (
            initialize_preconfigured_subagents,
            list_preconfigured_subagents,
            run_preconfigured_subagent,
            run_preconfigured_subagent_async,
            get_preconfigured_subagent_config,
            reload_preconfigured_subagents,
        )
        async_default = config['tools'].get('subagent_async_default', True)
        # Initialize without tools first, will update later
        preconf_count = initialize_preconfigured_subagents(model, str(workspace_dir), None, async_default)
        if preconf_count > 0:
            preconf_subagent_tools = [
                list_preconfigured_subagents,
                run_preconfigured_subagent,
                run_preconfigured_subagent_async,
                get_preconfigured_subagent_config,
                reload_preconfigured_subagents,
            ]
            tools.extend(preconf_subagent_tools)
            print(f"{Colors.GREEN}✅ Loaded {preconf_count} pre-configured subagent(s){Colors.RESET}")
    
    # Initialize skills
    skill_loader = None
    if config['skills'].get('enabled'):
        skills_dir = Path(config['skills']['skills_dir'])
        if not skills_dir.is_absolute():
            # Make relative to the installed package (src directory)
            skills_dir = Path(__file__).parent / skills_dir.name
        if skills_dir.exists():
            skill_loader = initialize_skills(str(skills_dir))
            tools.append(get_skill)
            print(f"{Colors.GREEN}✅ Loaded skill tool{Colors.RESET}")
    
    # Load system prompt
    prompt_path = Path(config['agent']['system_prompt_path'])
    if not prompt_path.is_absolute():
        prompt_path = Path(__file__).parent / "config" / prompt_path
    
    system_prompt = prompt_path.read_text(encoding="utf-8")
    
    # Inject skills metadata
    if skill_loader:
        metadata = skill_loader.get_metadata_prompt()
        system_prompt = system_prompt.replace("{SKILLS_METADATA}", metadata)
    else:
        system_prompt = system_prompt.replace("{SKILLS_METADATA}", "")
    
    # Inject search tool guidance
    system_prompt = system_prompt.replace("{SEARCH_TOOL_GUIDANCE}", search_tool_guidance)
    
    # Inject MCP tools description
    system_prompt = system_prompt.replace("{MCP_TOOLS}", mcp_tools_desc)
    
    # Add workspace context
    system_prompt += f"\n\n## Current Workspace\nWorking directory: `{workspace_dir.absolute()}`"
    
    # Prepare hooks
    hooks = []
    
    # Add tool logger hook
    tool_logger = ToolLoggerHook(verbosity=TOOL_VERBOSITY)
    hooks.append(tool_logger)
    
    # Use dynamic optimizer wrapper that can switch at runtime
    from src.hooks.dynamic_optimizer import DynamicOptimizerHook
    dynamic_optimizer = DynamicOptimizerHook(
        config=config,
        session_manager=session_manager,
        workspace_dir=str(workspace_dir),
        session_id=session_id
    )
    hooks.append(dynamic_optimizer)
    
    # Add async subagent hook for deferred result injection
    from src.hooks.async_subagent_hook import AsyncSubagentHook
    async_subagent_hook = AsyncSubagentHook()
    hooks.append(async_subagent_hook)
    
    optimizer_type = config['context'].get('optimizer_type', 'summarization')
    print(f"{Colors.GREEN}✅ Dynamic context optimization enabled ({optimizer_type}){Colors.RESET}")
    
    # Print unified session ID once
    print(f"{Colors.CYAN}📁 Session ID: {session_id}{Colors.RESET}")
    
    # Update subagent orchestrator with all collected tools (excluding subagent tools to avoid recursion)
    if config['tools'].get('enable_subagents', True):
        from src.tools.subagent_tool import _orchestrator
        if _orchestrator:
            # Filter out subagent tools to prevent recursive calls
            subagent_tool_names = {'create_subagent', 'run_subagent', 'run_subagent_sync', 'run_subagent_async', 'list_subagents', 'get_subagent_status', 'get_async_tasks_status', 'get_subagent_role'}
            preconf_tool_names = {'list_preconfigured_subagents', 'run_preconfigured_subagent', 'run_preconfigured_subagent_async', 'get_preconfigured_subagent_config', 'reload_preconfigured_subagents'}
            all_subagent_tool_names = subagent_tool_names | preconf_tool_names
            filtered_tools = [t for t in tools if getattr(t, '__name__', '') not in all_subagent_tool_names]
            _orchestrator.tools = filtered_tools
            _orchestrator.agent_factory.tools = filtered_tools
        
        # Update pre-configured subagent factory with tools
        from src.tools.preconfigured_subagent_tool import get_factory
        preconf_factory = get_factory()
        if preconf_factory:
            preconf_factory.all_tools = filtered_tools
            # Re-register tools
            from src.preconfigured_subagents.factory import register_tool
            for tool_func in filtered_tools:
                tool_name = getattr(tool_func, '__name__', str(tool_func))
                register_tool(tool_name, tool_func)
    
    # Create agent with Strands 1.0+ API
    agent = Agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        hooks=hooks,
        session_manager=session_manager
    )
    
    # Ensure agent starts with empty context for new sessions
    agent.messages.clear()
    
    print()
    return agent, dynamic_optimizer, tool_logger


def clean_orphaned_tool_calls(messages: list) -> list:
    """Remove orphaned toolUse and toolResult blocks to maintain proper pairing"""
    if not messages:
        return messages
    
    # Collect all toolUse IDs and toolResult IDs
    tool_use_ids = set()
    tool_result_ids = set()
    
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if "toolUse" in block:
                        tool_use_ids.add(block["toolUse"]["toolUseId"])
                    elif "toolResult" in block:
                        tool_result_ids.add(block["toolResult"]["toolUseId"])
    
    # Find properly paired tool calls
    paired_ids = tool_use_ids & tool_result_ids
    
    cleaned_messages = []
    
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            cleaned_content = []
            for block in content:
                if isinstance(block, dict):
                    if "toolUse" in block:
                        tool_use_id = block["toolUse"]["toolUseId"]
                        if tool_use_id in paired_ids:
                            cleaned_content.append(block)
                    elif "toolResult" in block:
                        tool_use_id = block["toolResult"]["toolUseId"]
                        if tool_use_id in paired_ids:
                            cleaned_content.append(block)
                    else:
                        cleaned_content.append(block)
                else:
                    cleaned_content.append(block)
            
            # Keep message if it has content after cleaning
            if cleaned_content:
                cleaned_msg = msg.copy()
                cleaned_msg["content"] = cleaned_content
                cleaned_messages.append(cleaned_msg)
        else:
            cleaned_messages.append(msg)
    
    return cleaned_messages


async def run_interactive(agent: Agent, workspace_dir: Path, config: dict, dynamic_optimizer=None, tool_logger=None):
    """Run interactive session"""
    
    # Initialize context tracker and verbosity level
    context_tracker = ContextTracker()
    verbosity_level = "high"  # Default: high verbosity
    
    # Setup prompt_toolkit
    kb = KeyBindings()
    
    @kb.add("c-u")
    def _(event):
        event.current_buffer.reset()
    
    @kb.add("c-l")
    def _(event):
        event.app.renderer.clear()
    
    @kb.add("c-j")
    def _(event):
        event.current_buffer.insert_text("\n")
    
    session = PromptSession(
        history=InMemoryHistory(),
        auto_suggest=AutoSuggestFromHistory(),
        key_bindings=kb,
        style=Style.from_dict({"prompt": "#00ff00 bold"})
    )
    
    print(f"{Colors.DIM}Type /help for commands, /exit to quit{Colors.RESET}\n")
    
    last_interrupt_time = 0
    
    while True:
        try:
            user_input = await session.prompt_async(
                [("class:prompt", "You: ")],
                multiline=False
            )
        except KeyboardInterrupt:
            # Double Ctrl+C within 2 seconds to quit
            current_time = time.time()
            if current_time - last_interrupt_time < 2:
                print(f"\n{Colors.CYAN}👋 Goodbye!{Colors.RESET}\n")
                break
            last_interrupt_time = current_time
            print()
            continue
        except EOFError:
            break
            
        if not user_input.strip():
            continue
        
        # Handle commands
        if user_input.startswith("/"):
                cmd = user_input.lower().strip()
                
                if cmd in ["/exit", "/quit", "/q"]:
                    print(f"\n{Colors.CYAN}👋 Goodbye!{Colors.RESET}\n")
                    break
                
                elif cmd == "/help":
                    print_help()
                    continue
                
                elif cmd.startswith("/plan-config"):
                    parts = cmd.split()
                    plan_cfg = config.setdefault('plan_mode', {})
                    
                    if len(parts) == 1:
                        # Show current plan mode config
                        print(f"\n{Colors.BRIGHT_CYAN}Plan Mode Configuration:{Colors.RESET}")
                        print(f"  {Colors.GREEN}timeout{Colors.RESET}    : {plan_cfg.get('timeout', 30)}s")
                        print(f"  {Colors.GREEN}questions{Colors.RESET}  : {plan_cfg.get('num_questions', 3)}")
                        print(f"  {Colors.GREEN}auto-detect{Colors.RESET}: {'on' if plan_cfg.get('auto_detect', False) else 'off'}")
                        print(f"\n{Colors.DIM}Usage: /plan-config <setting> <value>{Colors.RESET}")
                        print(f"  {Colors.CYAN}/plan-config timeout 45{Colors.RESET}     - Set timeout to 45 seconds")
                        print(f"  {Colors.CYAN}/plan-config auto on{Colors.RESET}        - Enable auto-detection")
                        print(f"  {Colors.CYAN}/plan-config auto off{Colors.RESET}       - Disable auto-detection")
                        print()
                    elif len(parts) == 3:
                        setting, value = parts[1], parts[2]
                        if setting == "timeout":
                            try:
                                timeout_val = int(value)
                                if 5 <= timeout_val <= 120:
                                    plan_cfg['timeout'] = timeout_val
                                    print(f"{Colors.GREEN}✓ Plan mode timeout set to {timeout_val}s{Colors.RESET}\n")
                                else:
                                    print(f"{Colors.RED}Timeout must be between 5 and 120 seconds{Colors.RESET}\n")
                            except ValueError:
                                print(f"{Colors.RED}Invalid timeout value{Colors.RESET}\n")
                        elif setting == "auto":
                            if value in ["on", "true", "1"]:
                                plan_cfg['auto_detect'] = True
                                print(f"{Colors.GREEN}✓ Plan mode auto-detection enabled{Colors.RESET}\n")
                            elif value in ["off", "false", "0"]:
                                plan_cfg['auto_detect'] = False
                                print(f"{Colors.GREEN}✓ Plan mode auto-detection disabled{Colors.RESET}\n")
                            else:
                                print(f"{Colors.RED}Use 'on' or 'off' for auto-detect{Colors.RESET}\n")
                        else:
                            print(f"{Colors.RED}Unknown setting: {setting}{Colors.RESET}\n")
                    else:
                        print(f"{Colors.RED}Usage: /plan-config [timeout|auto] <value>{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/plan"):
                    # Plan mode - run interactive clarification
                    plan_cfg = config.get('plan_mode', {})
                    plan_config = PlanModeConfig(
                        timeout_seconds=plan_cfg.get('timeout', 30),
                        num_questions=plan_cfg.get('num_questions', 3),
                        auto_detect=False,  # Explicit /plan command, no auto-detect needed
                        vagueness_threshold=0.6
                    )
                    
                    try:
                        plan_result = await run_plan_mode(user_input, agent, plan_config)
                        # Use enriched prompt for agent processing
                        user_input = plan_result.enriched_prompt
                        print(f"\n{Colors.DIM}Proceeding with clarified requirements...{Colors.RESET}\n")
                        # Don't continue - fall through to agent processing
                    except Exception as e:
                        print(f"{Colors.YELLOW}⚠️  Plan mode error: {e}{Colors.RESET}\n")
                        continue
                
                elif cmd == "/subagents":
                    # Show sub-agent status
                    try:
                        from src.tools.subagent_tool import _orchestrator
                        if _orchestrator:
                            result = _orchestrator.list_subagents()
                            print(f"\n{Colors.BRIGHT_CYAN}{result}{Colors.RESET}\n")
                        else:
                            print(f"\n{Colors.YELLOW}Sub-agent system not initialized{Colors.RESET}\n")
                    except Exception as e:
                        print(f"\n{Colors.RED}Error checking sub-agents: {e}{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/subagent-mode"):
                    # Toggle or show subagent async mode
                    try:
                        from src.tools.subagent_tool import get_async_default, set_async_default
                        parts = cmd.split()
                        if len(parts) == 1:
                            # Show current mode
                            current = get_async_default()
                            print(f"\n{Colors.BRIGHT_CYAN}Subagent mode:{Colors.RESET} {'async' if current else 'sync'}")
                            print(f"  /subagent-mode async  - Run subagents in background")
                            print(f"  /subagent-mode sync   - Wait for subagent results")
                            print()
                        elif len(parts) == 2:
                            if parts[1] == "async":
                                set_async_default(True)
                                print(f"\n{Colors.GREEN}✅ Subagent mode set to: async{Colors.RESET}\n")
                            elif parts[1] == "sync":
                                set_async_default(False)
                                print(f"\n{Colors.GREEN}✅ Subagent mode set to: sync{Colors.RESET}\n")
                            else:
                                print(f"\n{Colors.RED}Invalid mode. Use 'async' or 'sync'{Colors.RESET}\n")
                        else:
                            print(f"\n{Colors.RED}Usage: /subagent-mode [async|sync]{Colors.RESET}\n")
                    except Exception as e:
                        print(f"\n{Colors.RED}Error: {e}{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/preconf"):
                    # Show pre-configured subagents
                    try:
                        from src.tools.preconfigured_subagent_tool import get_registry
                        registry = get_registry()
                        if registry:
                            parts = cmd.split()
                            if len(parts) == 1:
                                # List all pre-configured subagents
                                result = registry.format_list()
                                print(f"\n{Colors.BRIGHT_CYAN}{result}{Colors.RESET}\n")
                            elif len(parts) == 2:
                                # Show specific subagent config
                                agent_name = parts[1]
                                config_obj = registry.get(agent_name)
                                if config_obj:
                                    print(f"\n{Colors.BRIGHT_CYAN}Pre-configured Subagent: {agent_name}{Colors.RESET}")
                                    print(f"  Description: {config_obj.description or 'N/A'}")
                                    print(f"  Model: {config_obj.model.model_id}")
                                    print(f"  Timeout: {config_obj.timeout}s")
                                    print(f"  Tools: {', '.join(config_obj.tools) if config_obj.tools else 'all'}")
                                    print(f"\n{Colors.DIM}System Prompt:{Colors.RESET}")
                                    print(f"  {config_obj.system_prompt[:200]}..." if len(config_obj.system_prompt) > 200 else f"  {config_obj.system_prompt}")
                                    print()
                                else:
                                    available = ", ".join(registry.list_names()) or "none"
                                    print(f"\n{Colors.RED}Subagent '{agent_name}' not found. Available: {available}{Colors.RESET}\n")
                            elif len(parts) == 3 and parts[1] == "reload":
                                # Reload configs
                                count = registry.reload()
                                print(f"\n{Colors.GREEN}✅ Reloaded {count} pre-configured subagent(s){Colors.RESET}\n")
                            else:
                                print(f"\n{Colors.RED}Usage: /preconf [agent_name] | /preconf reload{Colors.RESET}\n")
                        else:
                            print(f"\n{Colors.YELLOW}Pre-configured subagent system not initialized{Colors.RESET}\n")
                    except Exception as e:
                        print(f"\n{Colors.RED}Error: {e}{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/optimizer"):
                    parts = cmd.split()
                    if len(parts) == 1:
                        # Show current optimizer
                        current_optimizer = dynamic_optimizer.current_optimizer if dynamic_optimizer else config['context'].get('optimizer_type', 'summarization')
                        print(f"\n{Colors.BRIGHT_CYAN}Current optimizer:{Colors.RESET} {current_optimizer}")
                        print(f"{Colors.BRIGHT_CYAN}Available optimizers:{Colors.RESET}")
                        print(f"  {Colors.GREEN}smart{Colors.RESET}        - Selective content trimming based on message type")
                        print(f"  {Colors.YELLOW}summarization{Colors.RESET} - AI-powered message summarization")
                        print(f"  {Colors.CYAN}trimming{Colors.RESET}     - Simple rule-based content trimming")
                        print()
                    elif len(parts) == 2 and parts[1] in ["smart", "summarization", "trimming"]:
                        new_optimizer = parts[1]
                        current_optimizer = config['context'].get('optimizer_type', 'summarization')
                        
                        if new_optimizer == current_optimizer:
                            print(f"{Colors.YELLOW}Already using {new_optimizer} optimizer{Colors.RESET}\n")
                        else:
                            # Switch optimizer dynamically
                            if dynamic_optimizer and dynamic_optimizer.switch_optimizer(new_optimizer):
                                print(f"{Colors.GREEN}✅ Switched to {new_optimizer} optimizer{Colors.RESET}\n")
                            else:
                                print(f"{Colors.RED}❌ Failed to switch optimizer{Colors.RESET}\n")
                    else:
                        print(f"{Colors.RED}Usage: /optimizer [smart|summarization]{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/nag"):
                    parts = cmd.split()
                    if len(parts) == 1:
                        print(f"\n{Colors.BRIGHT_CYAN}Current verbosity level:{Colors.RESET} {verbosity_level}")
                        print(f"{Colors.BRIGHT_CYAN}Available levels:{Colors.RESET}")
                        print(f"  {Colors.GREEN}high{Colors.RESET}   - Full verbosity, save all results to files")
                        print(f"  {Colors.YELLOW}normal{Colors.RESET} - Moderate verbosity, save only large results (>2000 chars)")
                        print(f"  {Colors.RED}low{Colors.RESET}    - Minimal verbosity, no auto-save, brief responses only")
                        print()
                    elif len(parts) == 2 and parts[1] in ["low", "normal", "high"]:
                        verbosity_level = parts[1]
                        
                        # Update orchestrator verbosity
                        try:
                            from src.dynamic_agents.orchestrator import DynamicSubAgentOrchestrator
                            DynamicSubAgentOrchestrator.set_verbosity(verbosity_level)
                        except ImportError:
                            pass
                        
                        # Update system prompt based on verbosity level
                        verbosity_instructions = {
                            "low": "\n\nVERBOSITY: LOW - Be extremely concise. Provide minimal explanations, very brief conclusions. DO NOT create documentation files unless explicitly requested. DO NOT generate summary files, architecture docs, or any markdown files beyond what the user specifically asks for.",
                            "normal": "\n\nVERBOSITY: NORMAL - Be moderately verbose. Provide clear but concise explanations. Only create documentation when explicitly requested.",
                            "high": ""  # No additional instruction, use default behavior
                        }
                        
                        # Add verbosity instruction to system prompt
                        if hasattr(agent, 'system_prompt'):
                            base_prompt = agent.system_prompt.split('\n\nVERBOSITY:')[0]  # Remove existing verbosity instruction
                            agent.system_prompt = base_prompt + verbosity_instructions[verbosity_level]
                        
                        level_colors = {"low": Colors.RED, "normal": Colors.YELLOW, "high": Colors.GREEN}
                        print(f"{Colors.GREEN}✓ Verbosity set to: {level_colors[verbosity_level]}{verbosity_level}{Colors.RESET}\n")
                    else:
                        print(f"{Colors.RED}Usage: /nag [low|normal|high]{Colors.RESET}\n")
                    continue
                
                elif cmd == "/context-snapshot":
                    # Save current context snapshot
                    try:
                        # Get current session ID from optimizer hook
                        current_session_id = None
                        for hook in getattr(agent.hooks, '_hooks', []):
                            if hasattr(hook, 'current_session_id'):
                                current_session_id = hook.current_session_id
                                break
                        
                        # Also check callbacks
                        if not current_session_id and hasattr(agent, 'hooks') and hasattr(agent.hooks, '_callbacks'):
                            for event_type, callbacks in agent.hooks._callbacks.items():
                                for callback in callbacks:
                                    if hasattr(callback, '__self__') and hasattr(callback.__self__, 'current_session_id'):
                                        current_session_id = callback.__self__.current_session_id
                                        break
                                if current_session_id:
                                    break
                        
                        if not current_session_id:
                            current_session_id = str(int(time.time() * 1000))
                        
                        # Create context snapshot
                        context_data = {
                            "session_id": current_session_id,
                            "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                            "context_snapshot": agent.messages,
                            "message_count": len(agent.messages),
                            "snapshot_type": "manual"
                        }
                        
                        # Save to context snapshot file
                        sessions_dir = workspace_dir / ".sessions"
                        sessions_dir.mkdir(exist_ok=True)
                        context_file = sessions_dir / f"context_{current_session_id}.json"
                        
                        import json
                        with open(context_file, 'w', encoding='utf-8') as f:
                            json.dump(context_data, f, indent=2, ensure_ascii=False)
                        
                        print(f"{Colors.GREEN}✓ Context snapshot saved: {context_file}{Colors.RESET}\n")
                        
                    except Exception as e:
                        print(f"{Colors.RED}Error saving context snapshot: {e}{Colors.RESET}\n")
                    continue
                
                elif cmd == "/clear":
                    agent.messages.clear()
                    print(f"{Colors.YELLOW}✓ Conversation history cleared{Colors.RESET}\n")
                    continue
                
                elif cmd == "/mcp":
                    # Show registered MCP servers and tools
                    from src.tools.mcp_tools import _mcp_servers, _mcp_tools
                    
                    if not _mcp_servers:
                        print(f"{Colors.YELLOW}No MCP servers registered{Colors.RESET}\n")
                    else:
                        print(f"{Colors.CYAN}Registered MCP Servers:{Colors.RESET}")
                        for server_name in _mcp_servers.keys():
                            print(f"  {Colors.GREEN}• {server_name}{Colors.RESET}")
                            # Show tools for this server
                            server_tools = [k for k in _mcp_tools.keys() if k.startswith(f"{server_name}___")]
                            for tool_key in server_tools:
                                tool_info = _mcp_tools[tool_key]
                                print(f"    - {tool_info['name']}: {tool_info['description']}")
                        print()
                    continue
                
                elif cmd.startswith("/tools"):
                    # Toggle tool output verbosity
                    global TOOL_VERBOSITY
                    parts = cmd.split()
                    current_verbosity = tool_logger.verbosity if tool_logger else TOOL_VERBOSITY
                    if len(parts) == 1:
                        print(f"\n{Colors.BRIGHT_CYAN}Tool output verbosity:{Colors.RESET} {current_verbosity}")
                        print(f"{Colors.BRIGHT_CYAN}Available levels:{Colors.RESET}")
                        print(f"  {Colors.RED}off{Colors.RESET}   - No tool output shown")
                        print(f"  {Colors.YELLOW}name{Colors.RESET}  - Show tool name only (default)")
                        print(f"  {Colors.GREEN}full{Colors.RESET}  - Show tool name, inputs, and outputs")
                        print(f"  {Colors.CYAN}debug{Colors.RESET} - Show raw event structure (for debugging)")
                        print()
                    elif len(parts) == 2 and parts[1] in ["off", "name", "full", "debug"]:
                        TOOL_VERBOSITY = parts[1]
                        if tool_logger:
                            tool_logger.set_verbosity(parts[1])
                        level_colors = {"off": Colors.RED, "name": Colors.YELLOW, "full": Colors.GREEN, "debug": Colors.CYAN}
                        print(f"{Colors.GREEN}✓ Tool verbosity set to: {level_colors[TOOL_VERBOSITY]}{TOOL_VERBOSITY}{Colors.RESET}\n")
                    else:
                        print(f"{Colors.RED}Usage: /tools [off|name|full|debug]{Colors.RESET}\n")
                    continue
                
                elif cmd == "/stats":
                    # Show session statistics
                    print(f"{Colors.CYAN}Session Statistics:{Colors.RESET}")
                    
                    # Get current session ID
                    current_session_id = None
                    if hasattr(agent, 'session_manager') and agent.session_manager:
                        current_session_id = agent.session_manager.session_id
                    
                    if current_session_id:
                        print(f"  Session ID: {current_session_id}")
                    
                    print(f"  Messages: {len(agent.messages)}")
                    
                    # Token count
                    total_tokens = context_tracker.count_messages_tokens(agent.messages)
                    print(f"  Tokens: {total_tokens:,}")
                    
                    # Context optimization stats
                    if hasattr(agent, 'hooks'):
                        for hook in getattr(agent.hooks, '_hooks', []):
                            if hasattr(hook, 'stats'):
                                stats = hook.stats
                                print(f"  Summarizations: {stats.get('summarization_count', 0)}")
                                print(f"  Max tokens: {stats.get('max_tokens', 'N/A'):,}")
                    print()
                    continue
                
                elif cmd == "/sessions":
                    # List available sessions with enhanced info
                    sessions_dir = workspace_dir / ".sessions"
                    if sessions_dir.exists():
                        session_files = list(sessions_dir.glob("session_*.json"))
                        
                        if session_files:
                            print(f"{Colors.CYAN}Available Sessions:{Colors.RESET}")
                            for session_file in sorted(session_files):
                                session_id = session_file.stem.replace("session_", "")
                                
                                try:
                                    import json
                                    with open(session_file, 'r') as f:
                                        session_data = json.load(f)
                                    
                                    timestamp = session_data.get('timestamp', 'Unknown')
                                    message_count = session_data.get('total_messages', len(session_data.get('messages', [])))
                                    total_tokens = session_data.get('total_tokens', 0)
                                    
                                    # Count message types if available
                                    messages = session_data.get('messages', [])
                                    type_counts = {}
                                    for msg in messages:
                                        msg_type = msg.get('type', 'unknown')
                                        type_counts[msg_type] = type_counts.get(msg_type, 0) + 1
                                    
                                    type_info = ", ".join([f"{t}:{c}" for t, c in type_counts.items()]) if type_counts else ""
                                    
                                    print(f"  {session_id} - {timestamp}")
                                    print(f"    {message_count} messages, {total_tokens:,} tokens")
                                    if type_info:
                                        print(f"    Types: {type_info}")
                                except Exception:
                                    print(f"  {session_id} - (corrupted)")
                        else:
                            print(f"{Colors.YELLOW}No sessions found{Colors.RESET}")
                    else:
                        print(f"{Colors.YELLOW}Sessions directory not found{Colors.RESET}")
                    print()
                    continue
                
                elif cmd.startswith("/load"):
                    parts = cmd.split()
                    if len(parts) != 2:
                        print(f"{Colors.RED}Usage: /load <session_id>{Colors.RESET}\n")
                        continue
                    
                    session_id = parts[1]
                    
                    # Try to load from old session JSON files
                    session_file = workspace_dir / ".sessions" / f"session_{session_id}.json"
                    
                    try:
                        if session_file.exists():
                            import json
                            with open(session_file, 'r') as f:
                                session_data = json.load(f)
                            
                            # Extract messages from old session format
                            messages = session_data.get('messages', [])
                            if messages:
                                agent.messages[:] = messages
                                print(f"{Colors.GREEN}Session loaded: {session_id} ({len(messages)} messages){Colors.RESET}\n")
                            else:
                                print(f"{Colors.YELLOW}Session {session_id} has no messages{Colors.RESET}\n")
                        else:
                            print(f"{Colors.RED}Session file not found: {session_file}{Colors.RESET}\n")
                            
                    except Exception as e:
                        print(f"{Colors.RED}Error loading session {session_id}: {e}{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/model"):
                    parts = cmd.split()
                    if len(parts) == 1:
                        # Show current model and available options
                        current = agent.model.get_current_model()
                        print(f"\n{Colors.BRIGHT_CYAN}Current Model:{Colors.RESET} {current}")
                        print(f"{Colors.BRIGHT_CYAN}Available Models:{Colors.RESET}")
                        for name, model_id in agent.model.available_models.items():
                            marker = " (current)" if name == current else ""
                            print(f"  {name} - {model_id}{marker}")
                        print()
                    elif len(parts) == 2:
                        # Switch model
                        new_model = parts[1]
                        if agent.model.switch_model(new_model):
                            print(f"{Colors.GREEN}Switched to model: {new_model}{Colors.RESET}\n")
                        else:
                            print(f"{Colors.RED}Invalid model: {new_model}. Use: sonnet4, sonnet4.5, haiku4.5{Colors.RESET}\n")
                    else:
                        print(f"{Colors.RED}Usage: /model [sonnet4|sonnet4.5|haiku4.5]{Colors.RESET}\n")
                    continue
                
                elif cmd.startswith("/compact"):
                    # Manual context optimization using current optimizer
                    if not agent.messages:
                        print(f"{Colors.YELLOW}No messages to compact{Colors.RESET}\n")
                        continue
                    
                    original_count = len(agent.messages)
                    
                    # Use proper token counting (same as optimizers)
                    def count_tokens_properly(messages):
                        import tiktoken
                        encoding = tiktoken.get_encoding("cl100k_base")
                        total_tokens = 0
                        for msg in messages:
                            content = msg.get("content", [])
                            if isinstance(content, list):
                                for block in content:
                                    if isinstance(block, dict) and "text" in block:
                                        total_tokens += len(encoding.encode(block["text"]))
                            total_tokens += 4  # Metadata overhead
                        return total_tokens
                    
                    original_tokens = count_tokens_properly(agent.messages)
                    
                    # Use the current optimizer to compact
                    if dynamic_optimizer:
                        # Create a mock event to trigger optimization
                        from strands.hooks import BeforeInvocationEvent
                        mock_event = BeforeInvocationEvent(agent=agent)
                        await dynamic_optimizer.on_before_invocation(mock_event)
                        
                        new_count = len(agent.messages)
                        new_tokens = count_tokens_properly(agent.messages)
                        print(f"✓ Compacted: {original_count} → {new_count} messages ({original_tokens} → {new_tokens} tokens)\n")
                    else:
                        print(f"{Colors.RED}No optimizer available{Colors.RESET}\n")
                    continue
                
                else:
                    print(f"{Colors.YELLOW}Unknown command: {cmd}{Colors.RESET}\n")
                    continue
        
        # Process with agent
        print(f"\n{Colors.BRIGHT_BLUE}🤖 Agent:{Colors.RESET}")
        
        try:
            # Clean up any orphaned tool calls before processing
            agent.messages = clean_orphaned_tool_calls(agent.messages)
            
            # Reset tool logger count for new turn
            if tool_logger:
                tool_logger.reset_count()
            
            # Stream response using Strands 1.0+ API
            import asyncio
            
            buffer = ""  # Accumulate text before printing
            last_update = asyncio.get_event_loop().time()
            FLUSH_TIMEOUT = 5.0  # 5 seconds timeout to consolidate chunks
            
            async def flush_buffer():
                """Print buffer and clear it"""
                nonlocal buffer
                if buffer:
                    print(buffer, end="", flush=True)
                    buffer = ""
            
            async for event in agent.stream_async(user_input):
                if "data" in event:
                    current_time = asyncio.get_event_loop().time()
                    new_chunk = event["data"]
                    
                    # Remove overlap between buffer and new chunk
                    if buffer and new_chunk:
                        # Find longest suffix of buffer that matches prefix of new_chunk
                        overlap_len = 0
                        max_check = min(len(buffer), len(new_chunk))
                        for i in range(1, max_check + 1):
                            if buffer[-i:] == new_chunk[:i]:
                                overlap_len = i
                        
                        # Remove overlapping part from new chunk
                        if overlap_len > 0:
                            new_chunk = new_chunk[overlap_len:]
                    
                    # Add to buffer
                    buffer += new_chunk
                    
                    # Flush if timeout exceeded
                    if current_time - last_update >= FLUSH_TIMEOUT:
                        await flush_buffer()
                        last_update = current_time
            
            # Flush remaining buffer
            await flush_buffer()
            print("\n")
        
        except KeyboardInterrupt:
            print(f"\n{Colors.YELLOW}⏸️  Interrupted - Ready for next input{Colors.RESET}\n")
        except Exception as e:
            print(f"\n{Colors.YELLOW}⚠️  Error: {e}{Colors.RESET}\n")


async def main():
    """Main entry point"""
    print_banner()
    
    # Load config
    config_path = Path(__file__).parent / "config" / "config.yaml"
    try:
        config = load_config(config_path)
    except Exception as e:
        print(f"{Colors.YELLOW}⚠️  Error loading config: {e}{Colors.RESET}")
        return
    
    # Setup workspace - use original PWD if available, otherwise current directory
    workspace_dir = Path(os.environ.get('PWD', Path.cwd()))
    
    # Create agent
    try:
        agent, dynamic_optimizer, tool_logger = await create_agent(config, workspace_dir)
    except Exception as e:
        print(f"{Colors.YELLOW}⚠️  Error creating agent: {e}{Colors.RESET}")
        return
    
    # Run interactive session
    await run_interactive(agent, workspace_dir, config, dynamic_optimizer, tool_logger)


def serve_main(host: str, port: int, workspace: str | None):
    """Start the HTTP server."""
    import uvicorn
    from src.server.app import create_app
    
    # Resolve workspace directory
    workspace_dir = Path(workspace) if workspace else Path(os.environ.get('PWD', Path.cwd()))
    workspace_dir = workspace_dir.resolve()
    
    if not workspace_dir.exists():
        print(f"{Colors.RED}Error: Workspace directory does not exist: {workspace_dir}{Colors.RESET}")
        return 1
    
    # Load config
    config_path = Path(__file__).parent / "config" / "config.yaml"
    try:
        config = load_config(config_path)
    except Exception as e:
        print(f"{Colors.YELLOW}⚠️  Error loading config: {e}{Colors.RESET}")
        config = {}
    
    # Create FastAPI app
    app = create_app(workspace_dir=workspace_dir, config=config)
    
    print(f"\n{Colors.BOLD}{Colors.BRIGHT_CYAN}╔══════════════════════════════════════════════════════════╗{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}║{Colors.RESET}  {Colors.BOLD}🔬 Zen Agent Server{Colors.RESET}                                    {Colors.BOLD}{Colors.BRIGHT_CYAN}║{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BRIGHT_CYAN}╚══════════════════════════════════════════════════════════╝{Colors.RESET}")
    print(f"\n{Colors.GREEN}📁 Workspace:{Colors.RESET} {workspace_dir}")
    print(f"{Colors.GREEN}🌐 Server URL:{Colors.RESET} http://{host}:{port}")
    print(f"{Colors.GREEN}📚 API Docs:{Colors.RESET} http://{host}:{port}/docs")
    print(f"\n{Colors.DIM}Press Ctrl+C to stop the server{Colors.RESET}\n")
    
    try:
        uvicorn.run(app, host=host, port=port, log_level="info")
        return 0
    except OSError as e:
        if "Address already in use" in str(e) or e.errno == 48:  # 48 is EADDRINUSE on macOS
            print(f"{Colors.RED}Error: Port {port} is already in use{Colors.RESET}")
            return 1
        raise


def cli_main():
    """CLI entry point"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Zen Agent CLI - AI Coding & Deep Research")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Interactive mode (default, no subcommand needed)
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    parser.add_argument("--tmux", action="store_true", help="Launch inside tmux for sticky status bar")
    
    # Serve command
    serve_parser = subparsers.add_parser("serve", help="Start the HTTP API server")
    serve_parser.add_argument("--host", default="127.0.0.1", help="Host to bind to (default: 127.0.0.1)")
    serve_parser.add_argument("--port", type=int, default=8080, help="Port to bind to (default: 8080)")
    serve_parser.add_argument("--workspace", "-w", help="Workspace directory (default: current directory)")
    
    args = parser.parse_args()
    
    # Handle serve command
    if args.command == "serve":
        return serve_main(args.host, args.port, args.workspace)
    
    # Set debug mode globally
    global DEBUG_MODE
    DEBUG_MODE = args.debug
    
    # Handle tmux launch
    if args.tmux:
        from src.ui.tmux_launcher import launch_in_tmux, is_inside_tmux
        if not is_inside_tmux():
            launch_in_tmux()  # This will exec into tmux, won't return
            return
    
    # Initialize tmux status bar if inside tmux
    from src.ui.tmux_launcher import ensure_tmux_status_bar, is_inside_tmux
    if is_inside_tmux():
        ensure_tmux_status_bar()
        print(f"{Colors.GREEN}✅ tmux status bar enabled for subagent tracking{Colors.RESET}")
    
    asyncio.run(main())


def run():
    """Entry point for uv run command"""
    cli_main()


if __name__ == "__main__":
    cli_main()
