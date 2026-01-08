"""Generate clarifying questions using LLM"""

import json
from dataclasses import dataclass
from typing import Optional

from strands import Agent


@dataclass
class ClarifyingQuestion:
    """A clarifying question with options"""
    question: str
    options: list[str]
    context: str  # Why this question matters
    category: str  # tech_stack, features, deployment, etc.


QUESTION_GENERATION_PROMPT = """You are helping clarify a vague app/project request. Generate exactly 3 clarifying questions to understand the user's needs better.

User's request: "{user_input}"

Generate questions that cover the most important missing aspects. Each question should have exactly 3 options that represent common choices.

IMPORTANT RULES:
1. Options should be practical, real-world choices (not generic placeholders)
2. First option should be the most common/sensible default
3. Questions should be concise and clear
4. Cover different aspects (don't ask similar questions)

Respond with ONLY valid JSON in this exact format:
{{
    "questions": [
        {{
            "question": "What technology stack do you prefer?",
            "options": ["React + Node.js + PostgreSQL", "Vue + Python + MongoDB", "Plain HTML/CSS/JS + SQLite"],
            "context": "Determines project structure and dependencies",
            "category": "tech_stack"
        }},
        {{
            "question": "What's the primary use case?",
            "options": ["Personal project / learning", "Small team / startup MVP", "Enterprise / production system"],
            "context": "Affects architecture complexity and scalability needs",
            "category": "scale"
        }},
        {{
            "question": "How should users authenticate?",
            "options": ["No authentication needed", "Simple email/password", "OAuth (Google, GitHub, etc.)"],
            "context": "Determines security setup and user management",
            "category": "auth"
        }}
    ]
}}

Generate questions relevant to: "{user_input}"
"""


async def generate_clarifying_questions(
    user_input: str,
    agent: Agent,
    num_questions: int = 3
) -> list[ClarifyingQuestion]:
    """
    Generate clarifying questions using the LLM.
    
    Args:
        user_input: The user's vague request
        agent: The Strands agent to use for generation
        num_questions: Number of questions to generate (default: 3)
    
    Returns:
        List of ClarifyingQuestion objects
    """
    prompt = QUESTION_GENERATION_PROMPT.format(user_input=user_input)
    
    # Collect full response
    response_text = ""
    async for event in agent.stream_async(prompt):
        if "data" in event:
            response_text += event["data"]
    
    # Parse JSON from response
    try:
        # Find JSON in response (might have extra text)
        json_start = response_text.find("{")
        json_end = response_text.rfind("}") + 1
        
        if json_start >= 0 and json_end > json_start:
            json_str = response_text[json_start:json_end]
            data = json.loads(json_str)
            
            questions = []
            for q in data.get("questions", [])[:num_questions]:
                questions.append(ClarifyingQuestion(
                    question=q["question"],
                    options=q["options"][:3],  # Ensure max 3 options
                    context=q.get("context", ""),
                    category=q.get("category", "general")
                ))
            
            return questions
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        print(f"Warning: Failed to parse LLM response: {e}")
    
    # Fallback to default questions
    return get_default_questions(user_input)


def get_default_questions(user_input: str) -> list[ClarifyingQuestion]:
    """
    Return default clarifying questions when LLM generation fails.
    """
    return [
        ClarifyingQuestion(
            question="What technology stack do you prefer?",
            options=[
                "React + Node.js + PostgreSQL",
                "Python + FastAPI + SQLite", 
                "Plain HTML/CSS/JS (no framework)"
            ],
            context="Determines project structure and dependencies",
            category="tech_stack"
        ),
        ClarifyingQuestion(
            question="What's the scale of this project?",
            options=[
                "Personal project / learning exercise",
                "Small team / startup MVP",
                "Production system with multiple users"
            ],
            context="Affects architecture complexity",
            category="scale"
        ),
        ClarifyingQuestion(
            question="What's your deployment preference?",
            options=[
                "Local development only",
                "Simple cloud hosting (Vercel, Railway)",
                "Full infrastructure (Docker, AWS/GCP)"
            ],
            context="Determines DevOps setup",
            category="deployment"
        ),
    ]
