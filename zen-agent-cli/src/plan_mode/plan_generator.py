"""Generate implementation plan from clarified requirements"""

from dataclasses import dataclass
from typing import Optional

from strands import Agent

from .timed_prompt import TimedPromptResult
from .question_generator import ClarifyingQuestion


@dataclass
class PlanResult:
    """Result of plan generation"""
    original_request: str
    clarifications: dict[str, str]  # category -> answer
    enriched_prompt: str
    plan: Optional[str] = None


PLAN_GENERATION_PROMPT = """Based on the user's request and their clarifications, create a detailed implementation plan.

## Original Request
{original_request}

## Clarifications
{clarifications}

## Your Task
Create a structured implementation plan that includes:
1. Project structure (files and folders)
2. Key components to build
3. Implementation order (what to build first)
4. Any dependencies or setup needed

Be specific and actionable. The plan should be ready to execute.
"""


def build_enriched_prompt(
    original_request: str,
    questions: list[ClarifyingQuestion],
    answers: list[TimedPromptResult]
) -> str:
    """
    Build an enriched prompt combining original request with clarifications.
    
    Args:
        original_request: The user's original vague request
        questions: The clarifying questions that were asked
        answers: The user's answers (or auto-selected defaults)
    
    Returns:
        Enriched prompt string ready for the agent
    """
    # Build clarifications section
    clarifications = []
    for q, a in zip(questions, answers):
        source = ""
        if a.was_timeout:
            source = " (auto-selected due to timeout)"
        elif a.was_custom:
            source = " (custom answer)"
        
        clarifications.append(f"- **{q.category.replace('_', ' ').title()}**: {a.answer}{source}")
    
    clarifications_text = "\n".join(clarifications)
    
    # Build enriched prompt
    enriched = f"""## User Request
{original_request}

## Clarifications Gathered
{clarifications_text}

## Instructions
Based on the above request and clarifications, please proceed with implementation.
Create the necessary files and structure as specified.
"""
    
    return enriched


async def generate_plan(
    original_request: str,
    questions: list[ClarifyingQuestion],
    answers: list[TimedPromptResult],
    agent: Optional[Agent] = None
) -> PlanResult:
    """
    Generate an implementation plan from clarified requirements.
    
    Args:
        original_request: The user's original request
        questions: The clarifying questions asked
        answers: The user's answers
        agent: Optional agent to generate detailed plan
    
    Returns:
        PlanResult with enriched prompt and optional detailed plan
    """
    # Build clarifications dict
    clarifications = {}
    for q, a in zip(questions, answers):
        clarifications[q.category] = a.answer
    
    # Build enriched prompt
    enriched_prompt = build_enriched_prompt(original_request, questions, answers)
    
    result = PlanResult(
        original_request=original_request,
        clarifications=clarifications,
        enriched_prompt=enriched_prompt
    )
    
    # Optionally generate detailed plan
    if agent:
        clarifications_text = "\n".join([
            f"- {cat.replace('_', ' ').title()}: {ans}" 
            for cat, ans in clarifications.items()
        ])
        
        prompt = PLAN_GENERATION_PROMPT.format(
            original_request=original_request,
            clarifications=clarifications_text
        )
        
        plan_text = ""
        async for event in agent.stream_async(prompt):
            if "data" in event:
                plan_text += event["data"]
        
        result.plan = plan_text
    
    return result
