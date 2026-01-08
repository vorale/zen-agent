"""Tools for pre-configured subagents.

Provides tools to list and run pre-configured subagents.
"""

import asyncio
import time
from typing import Optional, List

from strands import tool

from src.preconfigured_subagents import (
    PreconfiguredSubagentRegistry,
    PreconfiguredSubagentFactory,
)

# Global instances (initialized at runtime)
_registry: Optional[PreconfiguredSubagentRegistry] = None
_factory: Optional[PreconfiguredSubagentFactory] = None
_async_default: bool = True


def initialize_preconfigured_subagents(
    base_model,
    workspace_dir: str,
    all_tools: List = None,
    async_default: bool = True,
) -> int:
    """Initialize the pre-configured subagent system.
    
    Args:
        base_model: Default model for subagents with inherit=True
        workspace_dir: Workspace directory path
        all_tools: List of all available tools
        async_default: Default async mode
        
    Returns:
        Number of subagents loaded
    """
    global _registry, _factory, _async_default
    
    from pathlib import Path
    workspace_path = Path(workspace_dir)
    
    _registry = PreconfiguredSubagentRegistry(workspace_path)
    count = _registry.load()
    
    _factory = PreconfiguredSubagentFactory(
        registry=_registry,
        base_model=base_model,
        workspace_dir=workspace_path,
        all_tools=all_tools or [],
    )
    
    _async_default = async_default
    
    return count


def get_registry() -> Optional[PreconfiguredSubagentRegistry]:
    """Get the registry instance."""
    return _registry


def get_factory() -> Optional[PreconfiguredSubagentFactory]:
    """Get the factory instance."""
    return _factory


@tool
def list_preconfigured_subagents() -> str:
    """
    List all available pre-configured subagents.
    
    Pre-configured subagents are defined in .pre-conf-subagents/*.yaml files.
    Each has its own system prompt, model config, and tool access.
    
    Returns:
        Formatted list of available pre-configured subagents
    """
    if not _registry:
        return "Pre-configured subagent system not initialized."
    
    return _registry.format_list()


@tool
async def run_preconfigured_subagent(agent_name: str, task: str) -> str:
    """
    Run a pre-configured subagent on a task.
    
    Pre-configured subagents have their own system prompts, models, and tools
    defined in .pre-conf-subagents/{agent_name}.yaml
    
    Args:
        agent_name: Name of the pre-configured subagent (filename without .yaml)
        task: The task description for the subagent to work on
        
    Returns:
        Result from the subagent (truncated if long, with file path)
    """
    if not _registry or not _factory:
        return "Pre-configured subagent system not initialized."
    
    if not _registry.exists(agent_name):
        available = ", ".join(_registry.list_names()) or "none"
        return f"Pre-configured subagent '{agent_name}' not found. Available: {available}"
    
    config = _registry.get(agent_name)
    
    try:
        # Update status
        _registry.update_status(agent_name, "RUNNING", current_task=task)
        
        # Get or create agent
        agent = _factory.get_or_create(agent_name)
        if not agent:
            _registry.update_status(agent_name, "FAILED", error="Failed to create agent")
            return f"Failed to create subagent '{agent_name}'"
        
        # Run with timeout
        timeout = config.timeout if config else 300
        
        start_time = time.time()
        
        try:
            result = await asyncio.wait_for(
                agent.invoke_async(task),
                timeout=timeout
            )
            result_str = str(result)
        except asyncio.TimeoutError:
            elapsed = time.time() - start_time
            _registry.update_status(agent_name, "TIMEOUT", elapsed=elapsed)
            return f"Subagent '{agent_name}' timed out after {timeout}s"
        
        elapsed = time.time() - start_time
        _registry.update_status(agent_name, "COMPLETED", elapsed=elapsed)
        
        # Truncate long results and save to file
        if len(result_str) > 500:
            from pathlib import Path
            result_file = Path(_factory.workspace_dir) / f"{agent_name}_result_{int(time.time())}.md"
            result_file.write_text(f"# Task\n{task}\n\n# Result\n{result_str}", encoding="utf-8")
            
            return f"{result_str[:500]}...\n\n[Full result saved to: {result_file}]"
        
        return result_str
        
    except Exception as e:
        _registry.update_status(agent_name, "FAILED", error=str(e))
        return f"Error running subagent '{agent_name}': {str(e)}"


@tool
async def run_preconfigured_subagent_async(agent_name: str, task: str) -> str:
    """
    Run a pre-configured subagent asynchronously in the background.
    
    Fires the task and returns IMMEDIATELY. Result will be injected later.
    
    Args:
        agent_name: Name of the pre-configured subagent
        task: The task description for the subagent to work on
        
    Returns:
        Confirmation that task started (result delivered later)
    """
    import logging
    from pathlib import Path
    
    # Setup file logger
    log_file = Path(_factory.workspace_dir if _factory else ".") / "subagent_debug.log"
    file_handler = logging.FileHandler(log_file, mode='a')
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(message)s'))
    logger = logging.getLogger("subagent_debug")
    logger.setLevel(logging.DEBUG)
    logger.handlers = [file_handler]
    
    logger.debug(f"run_preconfigured_subagent_async called: agent={agent_name}")
    
    if not _registry or not _factory:
        logger.debug("Registry or factory not initialized")
        return "Pre-configured subagent system not initialized."
    
    if not _registry.exists(agent_name):
        available = ", ".join(_registry.list_names()) or "none"
        logger.debug(f"Agent {agent_name} not found")
        return f"Pre-configured subagent '{agent_name}' not found. Available: {available}"
    
    config = _registry.get(agent_name)
    logger.debug(f"Got config for {agent_name}")
    
    # Get or create agent - this should be fast (cached)
    logger.debug(f"Getting/creating agent instance...")
    agent = _factory.get_or_create(agent_name)
    if not agent:
        logger.debug(f"Failed to create agent")
        return f"Failed to create subagent '{agent_name}'"
    
    logger.debug(f"Agent created successfully")
    
    # Update status
    _registry.update_status(agent_name, "RUNNING_ASYNC", current_task=task)
    
    timeout = config.timeout if config else 300
    logger.debug(f"Timeout set to {timeout}s")
    
    # Define the background work
    async def do_work():
        logger.debug(f"do_work started for {agent_name}")
        try:
            result = await asyncio.wait_for(
                agent.invoke_async(task),
                timeout=timeout
            )
            result_str = str(result)
            logger.debug(f"do_work completed, result length: {len(result_str)}")
            
            _registry.update_status(agent_name, "COMPLETED")
            
            # Truncate and save if needed
            if len(result_str) > 500:
                result_file = Path(_factory.workspace_dir) / f"{agent_name}_result_{int(time.time())}.md"
                result_file.write_text(f"# Task\n{task}\n\n# Result\n{result_str}", encoding="utf-8")
                return f"{result_str[:500]}...\n\n[Full result saved to: {result_file}]"
            
            return result_str
            
        except asyncio.TimeoutError:
            logger.debug(f"do_work timed out")
            _registry.update_status(agent_name, "TIMEOUT")
            return f"Subagent '{agent_name}' timed out after {timeout}s"
        except Exception as e:
            logger.debug(f"do_work error: {e}")
            _registry.update_status(agent_name, "FAILED", error=str(e))
            return f"Error: {str(e)}"
    
    # Use the same deferred manager approach as dynamic subagents
    from src.hooks.async_subagent_hook import get_deferred_manager
    
    logger.debug(f"Getting deferred manager...")
    deferred_manager = get_deferred_manager()
    
    logger.debug(f"Registering task...")
    task_id = deferred_manager.register_task(agent_name, task, do_work())
    
    logger.debug(f"Task registered: {task_id}")
    
    result_msg = f"🚀 Pre-configured subagent '{agent_name}' started in background (task: {task_id}).\n" \
           f"   The result will be delivered when ready.\n" \
           f"   You can continue with other work."
    
    logger.debug(f"Returning result message")
    file_handler.close()
    return result_msg


@tool
def get_preconfigured_subagent_config(agent_name: str) -> str:
    """
    Get the configuration of a pre-configured subagent.
    
    Shows system prompt, model config, tools, and other settings.
    
    Args:
        agent_name: Name of the pre-configured subagent
        
    Returns:
        Formatted configuration details
    """
    if not _registry:
        return "Pre-configured subagent system not initialized."
    
    config = _registry.get(agent_name)
    if not config:
        available = ", ".join(_registry.list_names()) or "none"
        return f"Pre-configured subagent '{agent_name}' not found. Available: {available}"
    
    lines = [
        f"# Pre-configured Subagent: {agent_name}",
        "",
        f"**Enabled:** {config.enabled}",
        f"**Description:** {config.description or 'N/A'}",
        "",
        "## Model",
        f"- Provider: {config.model.provider}",
        f"- Model ID: {config.model.model_id}",
        f"- Max Tokens: {config.model.max_tokens}",
        f"- Temperature: {config.model.temperature}",
        f"- Inherit: {config.model.inherit}",
        "",
        f"## Settings",
        f"- Timeout: {config.timeout}s",
        f"- Async Mode: {config.async_mode}",
        "",
        "## Tools",
    ]
    
    if config.tools:
        for tool_name in config.tools:
            lines.append(f"- {tool_name}")
    else:
        lines.append("- (all tools available)")
    
    if config.mcp_servers:
        lines.append("")
        lines.append("## MCP Servers")
        for server in config.mcp_servers:
            lines.append(f"- {server}")
    
    lines.append("")
    lines.append("## System Prompt")
    lines.append("```")
    lines.append(config.system_prompt)
    lines.append("```")
    
    return "\n".join(lines)


@tool
def reload_preconfigured_subagents() -> str:
    """
    Reload pre-configured subagents from disk.
    
    Use this after modifying .pre-conf-subagents/*.yaml files.
    
    Returns:
        Status message with count of loaded subagents
    """
    if not _registry:
        return "Pre-configured subagent system not initialized."
    
    # Clear factory cache
    if _factory:
        _factory.clear_cache()
    
    # Reload configs
    count = _registry.reload()
    
    return f"✅ Reloaded {count} pre-configured subagent(s)"
