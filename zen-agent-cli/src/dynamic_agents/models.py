"""Data models for dynamic sub-agents"""

from dataclasses import dataclass
from typing import List, Any, Optional

@dataclass
class AgentSpec:
    """Specification for creating a dynamic agent"""
    id: str
    role: str
    capabilities: List[str]
    tools: Optional[List[str]] = None

@dataclass
class AgentResult:
    """Result from a sub-agent execution"""
    agent_id: str
    result: str
    status: str  # COMPLETED, FAILED, TIMEOUT
    execution_time: float = 0.0
    error: Optional[str] = None
