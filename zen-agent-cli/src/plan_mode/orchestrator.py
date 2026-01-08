"""Plan Mode Orchestrator - Coordinates the full plan mode flow"""

from dataclasses import dataclass
from typing import Optional

from strands import Agent

from .vagueness_detector import is_vague_request
from .question_generator import generate_clarifying_questions, ClarifyingQuestion
from .timed_prompt import timed_prompt, TimedPromptResult
from .plan_generator import build_enriched_prompt
from .task_assigner import (
    generate_task_assignments,
    format_execution_plan,
    ExecutionPlan,
)


# ANSI Colors
CYAN = "\033[36m"
YELLOW = "\033[33m"
GREEN = "\033[32m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
BOLD = "\033[1m"
DIM = "\033[2m"
RESET = "\033[0m"


@dataclass
class PlanModeConfig:
    """Configuration for plan mode"""
    timeout_seconds: int = 30
    num_questions: int = 3
    auto_detect: bool = True  # Auto-detect vague inputs
    vagueness_threshold: float = 0.6
    generate_plan: bool = True  # Generate and print execution plan
    assign_tasks: bool = True  # Assign tasks to subagents


@dataclass
class PlanModeResult:
    """Result of running plan mode"""
    original_input: str
    was_triggered: bool
    questions: list[ClarifyingQuestion]
    answers: list[TimedPromptResult]
    enriched_prompt: str
    timeout_count: int  # How many questions timed out
    custom_count: int   # How many custom answers
    execution_plan: Optional[ExecutionPlan] = None  # Task assignments


async def run_plan_mode(
    user_input: str,
    agent: Agent,
    config: Optional[PlanModeConfig] = None
) -> PlanModeResult:
    """
    Run the full plan mode flow.
    
    Args:
        user_input: The user's input (may include /plan prefix)
        agent: The Strands agent for question generation
        config: Optional configuration
    
    Returns:
        PlanModeResult with enriched prompt ready for execution
    """
    config = config or PlanModeConfig()
    
    # Strip /plan prefix if present
    clean_input = user_input
    if user_input.lower().strip().startswith("/plan"):
        clean_input = user_input[5:].strip()
        if not clean_input:
            clean_input = "Build me an app"  # Default if just "/plan"
    
    print(f"\n{CYAN}{BOLD}🎯 Plan Mode Activated{RESET}")
    print(f"{DIM}I'll ask a few questions to understand your needs better.{RESET}")
    print(f"{DIM}Each question has a {config.timeout_seconds}s timeout - first option auto-selects if no response.{RESET}")
    
    # Generate clarifying questions
    print(f"\n{BLUE}Generating clarifying questions...{RESET}")
    
    questions = await generate_clarifying_questions(
        clean_input, 
        agent, 
        num_questions=config.num_questions
    )
    
    # Ask each question with timed prompt
    answers: list[TimedPromptResult] = []
    timeout_count = 0
    custom_count = 0
    
    for i, question in enumerate(questions, 1):
        print(f"\n{DIM}Question {i}/{len(questions)}{RESET}")
        
        result = await timed_prompt(
            question=question.question,
            options=question.options,
            timeout=config.timeout_seconds,
            default_option=0
        )
        
        answers.append(result)
        
        if result.was_timeout:
            timeout_count += 1
        if result.was_custom:
            custom_count += 1
    
    # Build clarifications dict for task assignment
    clarifications = {}
    for q, a in zip(questions, answers):
        clarifications[q.category] = a.answer
    
    # Build enriched prompt
    enriched_prompt = build_enriched_prompt(clean_input, questions, answers)
    
    # Generate execution plan with task assignments
    execution_plan = None
    if config.generate_plan and config.assign_tasks:
        print(f"\n{MAGENTA}Generating execution plan with task assignments...{RESET}")
        
        execution_plan = await generate_task_assignments(
            goal=clean_input,
            clarifications=clarifications,
            agent=agent
        )
        
        # Print the execution plan
        plan_output = format_execution_plan(execution_plan)
        print(plan_output)
        
        # Add plan to enriched prompt
        enriched_prompt = _add_plan_to_prompt(enriched_prompt, execution_plan)
    
    # Summary
    print(f"\n{GREEN}{BOLD}✅ Clarification Complete{RESET}")
    print(f"{DIM}Gathered {len(answers)} answers ({timeout_count} auto-selected, {custom_count} custom){RESET}")
    
    if execution_plan:
        task_count = len(execution_plan.tasks)
        assigned_count = sum(1 for t in execution_plan.tasks if t.assigned_to)
        print(f"{DIM}Generated {task_count} tasks ({assigned_count} assigned to subagents){RESET}")
    
    return PlanModeResult(
        original_input=clean_input,
        was_triggered=True,
        questions=questions,
        answers=answers,
        enriched_prompt=enriched_prompt,
        timeout_count=timeout_count,
        custom_count=custom_count,
        execution_plan=execution_plan
    )


def _add_plan_to_prompt(enriched_prompt: str, plan: ExecutionPlan) -> str:
    """Add execution plan details to the enriched prompt"""
    plan_section = "\n## Execution Plan\n"
    plan_section += f"Estimated Time: {plan.estimated_time}\n\n"
    plan_section += "### Tasks\n"
    
    for task in plan.tasks:
        agent_info = f"→ {task.assigned_to} ({task.agent_type})" if task.assigned_to else "→ Main Agent"
        deps = f" [depends on: {', '.join(task.dependencies)}]" if task.dependencies else ""
        plan_section += f"- [{task.task_id}] {task.task_description} {agent_info}{deps}\n"
    
    plan_section += "\n### Execution Order\n"
    for i, group in enumerate(plan.parallel_groups, 1):
        parallel = " (parallel)" if len(group) > 1 else ""
        plan_section += f"Phase {i}: {', '.join(group)}{parallel}\n"
    
    plan_section += "\n### Instructions\n"
    plan_section += "Execute tasks according to the plan above. For tasks assigned to subagents:\n"
    plan_section += "- Use `run_preconfigured_subagent()` for pre-configured agents\n"
    plan_section += "- Use `run_subagent()` for dynamic agents\n"
    plan_section += "- Tasks in the same phase can run in parallel using async variants\n"
    
    return enriched_prompt + plan_section


def should_trigger_plan_mode(user_input: str, config: Optional[PlanModeConfig] = None) -> bool:
    """
    Check if plan mode should be triggered for this input.
    
    Args:
        user_input: The user's input
        config: Optional configuration
    
    Returns:
        True if plan mode should be triggered
    """
    config = config or PlanModeConfig()
    
    # Explicit /plan command always triggers
    if user_input.lower().strip().startswith("/plan"):
        return True
    
    # Auto-detection if enabled
    if config.auto_detect:
        analysis = is_vague_request(user_input)
        return analysis.is_vague and analysis.confidence >= config.vagueness_threshold
    
    return False
