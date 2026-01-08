"""Detect if user input is vague and needs clarification"""

import re
from dataclasses import dataclass
from typing import Optional


@dataclass
class VaguenessAnalysis:
    """Analysis result of input vagueness"""
    is_vague: bool
    confidence: float  # 0.0 to 1.0
    reasons: list[str]
    missing_aspects: list[str]


# Keywords that indicate vague/high-level requests
VAGUE_INDICATORS = [
    "app", "application", "website", "site", "tool", "system",
    "something", "thing", "stuff", "simple", "basic", "quick",
    "build", "create", "make", "develop", "want", "need",
    "help me", "can you", "i want", "i need",
]

# Keywords that indicate specific/detailed requests
SPECIFIC_INDICATORS = [
    "react", "vue", "angular", "svelte", "next", "nuxt",
    "python", "javascript", "typescript", "rust", "go",
    "postgres", "mysql", "mongodb", "redis", "sqlite",
    "api", "rest", "graphql", "grpc",
    "docker", "kubernetes", "aws", "gcp", "azure",
    "authentication", "oauth", "jwt",
    "component", "function", "class", "module",
    "file", "directory", "folder",
    "bug", "fix", "error", "issue", "debug",
    "test", "spec", "unit", "integration",
]

# Aspects that should be clarified for app creation
CLARIFICATION_ASPECTS = [
    ("tech_stack", "Technology stack (frontend/backend frameworks)"),
    ("features", "Core features and functionality"),
    ("data_storage", "Data storage and persistence"),
    ("auth", "Authentication and user management"),
    ("deployment", "Deployment target and hosting"),
    ("scale", "Expected scale and performance needs"),
]


def is_vague_request(
    user_input: str,
    min_length: int = 100,
    vague_threshold: float = 0.5
) -> VaguenessAnalysis:
    """
    Analyze if user input is vague and needs clarification.
    
    Args:
        user_input: The user's input text
        min_length: Inputs shorter than this are more likely vague
        vague_threshold: Score threshold to consider input vague
    
    Returns:
        VaguenessAnalysis with detection results
    """
    input_lower = user_input.lower().strip()
    reasons = []
    missing_aspects = []
    
    # Score starts at 0.5 (neutral)
    vagueness_score = 0.5
    
    # Check 1: Length
    if len(input_lower) < min_length:
        vagueness_score += 0.15
        reasons.append(f"Short input ({len(input_lower)} chars)")
    
    # Check 2: Vague indicators
    vague_count = sum(1 for word in VAGUE_INDICATORS if word in input_lower)
    if vague_count >= 3:
        vagueness_score += 0.2
        reasons.append(f"Contains {vague_count} vague terms")
    elif vague_count >= 1:
        vagueness_score += 0.1
    
    # Check 3: Specific indicators (reduce vagueness)
    specific_count = sum(1 for word in SPECIFIC_INDICATORS if word in input_lower)
    if specific_count >= 3:
        vagueness_score -= 0.3
        reasons.append(f"Contains {specific_count} specific terms")
    elif specific_count >= 1:
        vagueness_score -= 0.15
    
    # Check 4: Question marks (asking for help vs giving instructions)
    if "?" in user_input:
        vagueness_score += 0.1
        reasons.append("Contains questions")
    
    # Check 5: Missing key aspects for app creation
    app_creation_keywords = ["build", "create", "make", "develop", "app", "application", "website", "tool"]
    is_app_creation = any(kw in input_lower for kw in app_creation_keywords)
    
    if is_app_creation:
        # Check for missing aspects
        aspect_keywords = {
            "tech_stack": ["react", "vue", "angular", "python", "node", "typescript", "javascript", "framework"],
            "features": ["feature", "functionality", "should", "must", "need to", "able to"],
            "data_storage": ["database", "storage", "persist", "save", "store", "postgres", "mysql", "mongo"],
            "auth": ["auth", "login", "user", "account", "sign"],
            "deployment": ["deploy", "host", "server", "cloud", "aws", "vercel", "docker"],
        }
        
        for aspect, keywords in aspect_keywords.items():
            if not any(kw in input_lower for kw in keywords):
                missing_aspects.append(aspect)
        
        if len(missing_aspects) >= 3:
            vagueness_score += 0.2
            reasons.append(f"Missing {len(missing_aspects)} key aspects")
    
    # Check 6: Single sentence
    sentences = [s.strip() for s in re.split(r'[.!?]', user_input) if s.strip()]
    if len(sentences) <= 1 and len(input_lower) < 80:
        vagueness_score += 0.1
        reasons.append("Single short sentence")
    
    # Clamp score
    vagueness_score = max(0.0, min(1.0, vagueness_score))
    
    return VaguenessAnalysis(
        is_vague=vagueness_score >= vague_threshold,
        confidence=vagueness_score,
        reasons=reasons,
        missing_aspects=missing_aspects
    )


def should_enter_plan_mode(user_input: str) -> bool:
    """
    Quick check if we should enter plan mode.
    
    Returns True if:
    - Input explicitly requests plan mode (/plan)
    - Input is detected as vague app creation request
    """
    input_lower = user_input.lower().strip()
    
    # Explicit plan mode request
    if input_lower.startswith("/plan"):
        return True
    
    # Check for vague app creation request
    analysis = is_vague_request(user_input)
    
    # Only enter plan mode for vague requests with high confidence
    return analysis.is_vague and analysis.confidence >= 0.6
