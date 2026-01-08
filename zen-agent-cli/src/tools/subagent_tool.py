"""Dynamic Sub-Agent Tool for Zen Agent CLI"""

from strands import tool
from typing import Optional, List
from src.dynamic_agents import DynamicSubAgentOrchestrator

# Global orchestrator instance
_orchestrator: Optional[DynamicSubAgentOrchestrator] = None

# Runtime config for async mode
_async_default: bool = True  # Default to async


def initialize_subagent_system(base_model, workspace_dir: str = ".", main_session_id: str = None, async_default: bool = True, tools: List = None):
    """Initialize the dynamic sub-agent system"""
    global _orchestrator, _async_default
    _orchestrator = DynamicSubAgentOrchestrator(base_model, workspace_dir, main_session_id, tools)
    _async_default = async_default


def set_async_default(enabled: bool):
    """Set the default async mode at runtime"""
    global _async_default
    _async_default = enabled


def get_async_default() -> bool:
    """Get current async default setting"""
    return _async_default


@tool
async def create_subagent(agent_id: str, role_description: str, capabilities: str = "") -> str:
    """
    Create a specialized sub-agent using Nuwa (PromptX methodology).
    
    Nuwa generates roles following the three-layer architecture:
    - Personality: Thinking patterns and cognitive approach
    - Principle: Workflows and behavioral guidelines
    - Knowledge: Only private/domain-specific information (not generic knowledge)
    
    The generated role files follow DPML format and are saved to .subagents/{agent_id}/
    
    Args:
        agent_id: Unique identifier for the agent (e.g., "project_manager", "researcher")
        role_description: Description of the agent's role (e.g., "Software Project Manager")
        capabilities: Comma-separated list of capabilities (e.g., "planning, coordination, risk_management")
        
    Returns:
        Confirmation message with created file locations
    """
    if not _orchestrator:
        return "Sub-agent system not initialized. Please restart the CLI."
    
    caps_list = [c.strip() for c in capabilities.split(",") if c.strip()] if capabilities else []
    
    try:
        result = await _orchestrator.create_subagent(agent_id, role_description, caps_list)
        return result
    except Exception as e:
        return f"Error creating sub-agent: {str(e)}"


@tool
async def run_subagent(agent_id: str, task: str) -> str:
    """
    Run a sub-agent on a task. Mode depends on system configuration.
    
    - If async mode (default): Fires background task, returns immediately
    - If sync mode: Waits for result, returns truncated output + filepath
    
    Use /subagent-mode command to check or toggle the current mode.
    
    Args:
        agent_id: The ID of the sub-agent to run
        task: The task description for the sub-agent to work on
        
    Returns:
        Depends on mode - either immediate confirmation or result summary
    """
    if not _orchestrator:
        return "Sub-agent system not initialized."
    
    try:
        if _async_default:
            result = await _orchestrator.run_subagent_async(agent_id, task)
        else:
            result = await _orchestrator.run_subagent(agent_id, task)
        return result
    except Exception as e:
        return f"Error running sub-agent: {str(e)}"


@tool
async def run_subagent_sync(agent_id: str, task: str) -> str:
    """
    Run a sub-agent synchronously (wait for result).
    
    Use this when you need the result immediately and cannot proceed without it.
    
    Args:
        agent_id: The ID of the sub-agent to run
        task: The task description for the sub-agent to work on
        
    Returns:
        Summary (first 200 chars) and filepath to full result if truncated
    """
    if not _orchestrator:
        return "Sub-agent system not initialized."
    
    try:
        result = await _orchestrator.run_subagent(agent_id, task)
        return result
    except Exception as e:
        return f"Error running sub-agent: {str(e)}"


@tool
async def run_subagent_async(agent_id: str, task: str) -> str:
    """
    Run a sub-agent asynchronously in the background.
    
    Fires the task and returns IMMEDIATELY. Result injected later automatically.
    
    Args:
        agent_id: The ID of the sub-agent to run
        task: The task description for the sub-agent to work on
        
    Returns:
        Confirmation that task started (result delivered later automatically)
    """
    if not _orchestrator:
        return "Sub-agent system not initialized."
    
    try:
        result = await _orchestrator.run_subagent_async(agent_id, task)
        return result
    except Exception as e:
        return f"Error running sub-agent async: {str(e)}"


@tool
def list_subagents() -> str:
    """
    List all created sub-agents and their status.
    
    Returns:
        List of sub-agents with their roles and status
    """
    if not _orchestrator:
        return "Sub-agent system not initialized."
    
    return _orchestrator.list_subagents()


@tool
def get_subagent_status(agent_id: Optional[str] = None) -> str:
    """
    Get the current status of sub-agents.
    
    Args:
        agent_id: Optional specific agent ID to check, or None for all agents
        
    Returns:
        Status information for sub-agents
    """
    if not _orchestrator:
        return "Sub-agent system not initialized."
    
    status = _orchestrator.get_agent_status(agent_id)
    
    if not status:
        return "No sub-agents found." if agent_id else "No active sub-agents."
    
    if agent_id:
        return f"Agent {agent_id}: {status.get('status', 'UNKNOWN')} - {status.get('role', 'No role')}"
    
    lines = ["Sub-Agent Status:"]
    for aid, data in status.items():
        lines.append(f"  - {aid}: {data.get('status', 'UNKNOWN')} ({data.get('role', 'Unknown role')})")
    
    return "\n".join(lines)


@tool
def get_async_tasks_status() -> str:
    """
    Get status of async subagent tasks (running and completed).
    
    Returns:
        Status of pending and completed async tasks
    """
    from src.hooks.async_subagent_hook import get_deferred_manager
    
    manager = get_deferred_manager()
    status = manager.get_status()
    
    lines = [
        f"Async Tasks Status:",
        f"  Pending: {status['pending']}",
        f"  Completed (waiting injection): {status['completed_waiting']}"
    ]
    
    if status['tasks']:
        lines.append("  Tasks:")
        for tid, info in status['tasks'].items():
            lines.append(f"    - {info['agent_id']}: {info['status']} ({info['elapsed']:.1f}s)")
    
    return "\n".join(lines)


@tool
def get_subagent_role(agent_id: str) -> str:
    """
    Get the role definition and methodology of a sub-agent.
    
    Use this tool when:
    - A sub-agent task failed and you need to take over
    - You want to understand how a sub-agent approaches tasks
    - You need to adopt a sub-agent's specialized methodology
    
    The role includes:
    - Personality: Thinking patterns and cognitive approach
    - Principles: Workflows and behavioral guidelines
    - Knowledge: Domain-specific information
    
    Args:
        agent_id: The ID of the sub-agent (e.g., "researcher", "coder")
        
    Returns:
        The full role definition content, or error if not found
    """
    import os
    import json
    from pathlib import Path
    
    if not _orchestrator:
        return "Sub-agent system not initialized."
    
    # Find the subagent directory
    agent_dir = Path(_orchestrator.workspace_dir) / ".subagents" / agent_id
    
    if not agent_dir.exists():
        return f"Sub-agent '{agent_id}' not found. Use list_subagents() to see available agents."
    
    # Try to read the role file
    role_file = agent_dir / "role" / agent_id / f"{agent_id}.role.md"
    
    # Also check alternative locations
    alt_role_file = agent_dir / "role" / f"{agent_id}.role.md"
    legacy_role_file = agent_dir / f"{agent_id}.role.md"
    
    role_content = None
    for rf in [role_file, alt_role_file, legacy_role_file]:
        if rf.exists():
            try:
                role_content = rf.read_text(encoding="utf-8")
                break
            except Exception:
                continue
    
    if not role_content:
        # Try to read metadata at least
        metadata_file = agent_dir / "metadata.json"
        if metadata_file.exists():
            try:
                with open(metadata_file, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                return f"""Sub-agent '{agent_id}' metadata:
- Role: {meta.get('role', 'Unknown')}
- Capabilities: {', '.join(meta.get('capabilities', []))}

Note: Full role definition file not found. The agent may use a simplified role."""
            except Exception:
                pass
        
        return f"Could not read role definition for sub-agent '{agent_id}'."
    
    # Return the role content with a header
    return f"""# Sub-agent Role: {agent_id}

{role_content}

---
Use this role definition to understand how the sub-agent approaches tasks.
If taking over a failed task, adopt similar methodology and thinking patterns."""
