"""Task Assigner - Assigns plan tasks to available subagents"""

import json
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any

from strands import Agent


@dataclass
class TaskAssignment:
    """A task assigned to a subagent"""
    task_id: str
    task_description: str
    assigned_to: Optional[str]  # subagent name or None for main agent
    agent_type: str  # "preconfigured", "dynamic", or "main"
    reason: str  # Why this agent was chosen
    dependencies: List[str] = field(default_factory=list)  # task_ids this depends on
    priority: int = 1  # 1=high, 2=medium, 3=low


@dataclass
class ExecutionPlan:
    """A complete execution plan with task assignments"""
    goal: str
    tasks: List[TaskAssignment]
    parallel_groups: List[List[str]]  # Groups of task_ids that can run in parallel
    estimated_time: str
    notes: List[str] = field(default_factory=list)


TASK_ASSIGNMENT_PROMPT = """You are a task planner. Given a goal and available subagents, create an execution plan with task assignments.

## Goal
{goal}

## Clarifications
{clarifications}

## Available Pre-configured Subagents
{preconfigured_agents}

## Available Dynamic Subagents
{dynamic_agents}

## Instructions
1. Break down the goal into specific, actionable tasks
2. Assign each task to the most appropriate agent based on their capabilities
3. Identify which tasks can run in parallel
4. If no subagent fits, assign to "main" (the main agent)

Respond with ONLY valid JSON:
{{
    "tasks": [
        {{
            "task_id": "task_1",
            "task_description": "Research best practices for X",
            "assigned_to": "researcher",
            "agent_type": "preconfigured",
            "reason": "Researcher agent specializes in gathering information",
            "dependencies": [],
            "priority": 1
        }},
        {{
            "task_id": "task_2", 
            "task_description": "Implement the core logic",
            "assigned_to": "coder",
            "agent_type": "preconfigured",
            "reason": "Coder agent handles implementation tasks",
            "dependencies": ["task_1"],
            "priority": 1
        }},
        {{
            "task_id": "task_3",
            "task_description": "Review the implementation",
            "assigned_to": "reviewer",
            "agent_type": "preconfigured", 
            "reason": "Reviewer agent checks code quality",
            "dependencies": ["task_2"],
            "priority": 2
        }}
    ],
    "parallel_groups": [
        ["task_1"],
        ["task_2"],
        ["task_3"]
    ],
    "estimated_time": "15-30 minutes",
    "notes": ["Task 1 and 2 could potentially run in parallel if independent"]
}}
"""


def get_available_agents() -> Dict[str, Any]:
    """Get all available subagents (pre-configured and dynamic)"""
    result = {
        "preconfigured": [],
        "dynamic": []
    }
    
    # Get pre-configured subagents
    try:
        from src.tools.preconfigured_subagent_tool import get_registry
        registry = get_registry()
        if registry:
            for name, config in registry.list_all().items():
                result["preconfigured"].append({
                    "name": name,
                    "description": config.description or "No description",
                    "tools": config.tools[:5] if config.tools else ["all"],
                    "system_prompt_preview": config.system_prompt[:200] + "..." if len(config.system_prompt) > 200 else config.system_prompt
                })
    except Exception:
        pass
    
    # Get dynamic subagents
    try:
        from src.tools.subagent_tool import _orchestrator
        if _orchestrator:
            for agent_id, status in _orchestrator.agent_status.items():
                result["dynamic"].append({
                    "name": agent_id,
                    "role": status.get("role", "Unknown"),
                    "status": status.get("status", "UNKNOWN"),
                    "capabilities": status.get("capabilities", [])
                })
    except Exception:
        pass
    
    return result


def format_agents_for_prompt(agents: Dict[str, Any]) -> tuple[str, str]:
    """Format agent info for the prompt"""
    preconf_lines = []
    for agent in agents["preconfigured"]:
        tools_str = ", ".join(agent["tools"][:3])
        preconf_lines.append(f"- **{agent['name']}**: {agent['description']}")
        preconf_lines.append(f"  Tools: {tools_str}")
    
    if not preconf_lines:
        preconf_lines = ["- None available"]
    
    dynamic_lines = []
    for agent in agents["dynamic"]:
        caps = ", ".join(agent["capabilities"][:3]) if agent["capabilities"] else "general"
        dynamic_lines.append(f"- **{agent['name']}**: {agent['role']} [{agent['status']}]")
        dynamic_lines.append(f"  Capabilities: {caps}")
    
    if not dynamic_lines:
        dynamic_lines = ["- None created yet"]
    
    return "\n".join(preconf_lines), "\n".join(dynamic_lines)


async def generate_task_assignments(
    goal: str,
    clarifications: Dict[str, str],
    agent: Agent
) -> ExecutionPlan:
    """
    Generate task assignments for a goal.
    
    Args:
        goal: The user's goal/request
        clarifications: Clarifications gathered from plan mode
        agent: The Strands agent for generation
    
    Returns:
        ExecutionPlan with task assignments
    """
    # Get available agents
    available_agents = get_available_agents()
    preconf_str, dynamic_str = format_agents_for_prompt(available_agents)
    
    # Format clarifications
    clarifications_str = "\n".join([
        f"- {cat.replace('_', ' ').title()}: {ans}"
        for cat, ans in clarifications.items()
    ]) if clarifications else "None provided"
    
    prompt = TASK_ASSIGNMENT_PROMPT.format(
        goal=goal,
        clarifications=clarifications_str,
        preconfigured_agents=preconf_str,
        dynamic_agents=dynamic_str
    )
    
    # Generate plan
    response_text = ""
    async for event in agent.stream_async(prompt):
        if "data" in event:
            response_text += event["data"]
    
    # Parse JSON
    try:
        json_start = response_text.find("{")
        json_end = response_text.rfind("}") + 1
        
        if json_start >= 0 and json_end > json_start:
            json_str = response_text[json_start:json_end]
            data = json.loads(json_str)
            
            tasks = []
            for t in data.get("tasks", []):
                tasks.append(TaskAssignment(
                    task_id=t.get("task_id", f"task_{len(tasks)+1}"),
                    task_description=t.get("task_description", ""),
                    assigned_to=t.get("assigned_to"),
                    agent_type=t.get("agent_type", "main"),
                    reason=t.get("reason", ""),
                    dependencies=t.get("dependencies", []),
                    priority=t.get("priority", 1)
                ))
            
            return ExecutionPlan(
                goal=goal,
                tasks=tasks,
                parallel_groups=data.get("parallel_groups", []),
                estimated_time=data.get("estimated_time", "Unknown"),
                notes=data.get("notes", [])
            )
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        print(f"Warning: Failed to parse task assignments: {e}")
    
    # Fallback - single task for main agent
    return ExecutionPlan(
        goal=goal,
        tasks=[TaskAssignment(
            task_id="task_1",
            task_description=goal,
            assigned_to=None,
            agent_type="main",
            reason="Fallback - no specific agent assignment",
            dependencies=[],
            priority=1
        )],
        parallel_groups=[["task_1"]],
        estimated_time="Unknown",
        notes=["Task assignment generation failed, using fallback"]
    )


def format_execution_plan(plan: ExecutionPlan) -> str:
    """Format execution plan for display"""
    lines = [
        f"\n{'='*60}",
        f"📋 EXECUTION PLAN",
        f"{'='*60}",
        f"\n🎯 Goal: {plan.goal}",
        f"⏱️  Estimated Time: {plan.estimated_time}",
        f"\n{'─'*60}",
        "📝 TASKS",
        f"{'─'*60}"
    ]
    
    for task in plan.tasks:
        agent_info = f"{task.assigned_to} ({task.agent_type})" if task.assigned_to else "Main Agent"
        priority_emoji = {1: "🔴", 2: "🟡", 3: "🟢"}.get(task.priority, "⚪")
        
        lines.append(f"\n{priority_emoji} [{task.task_id}] {task.task_description}")
        lines.append(f"   └─ Assigned to: {agent_info}")
        lines.append(f"   └─ Reason: {task.reason}")
        
        if task.dependencies:
            deps = ", ".join(task.dependencies)
            lines.append(f"   └─ Depends on: {deps}")
    
    if plan.parallel_groups:
        lines.append(f"\n{'─'*60}")
        lines.append("⚡ EXECUTION ORDER")
        lines.append(f"{'─'*60}")
        
        for i, group in enumerate(plan.parallel_groups, 1):
            tasks_str = ", ".join(group)
            parallel_note = " (can run in parallel)" if len(group) > 1 else ""
            lines.append(f"   Phase {i}: {tasks_str}{parallel_note}")
    
    if plan.notes:
        lines.append(f"\n{'─'*60}")
        lines.append("📌 NOTES")
        lines.append(f"{'─'*60}")
        for note in plan.notes:
            lines.append(f"   • {note}")
    
    lines.append(f"\n{'='*60}\n")
    
    return "\n".join(lines)
