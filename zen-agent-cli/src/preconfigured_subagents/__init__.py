"""Pre-configured Subagents System

Load and manage pre-configured subagents from .pre-conf-subagents/ directory.
Each subagent has its own YAML config file with system_prompt, model, tools, etc.
"""

from .config_loader import load_preconfigured_subagents, SubagentConfig
from .registry import PreconfiguredSubagentRegistry
from .factory import PreconfiguredSubagentFactory

__all__ = [
    "load_preconfigured_subagents",
    "SubagentConfig", 
    "PreconfiguredSubagentRegistry",
    "PreconfiguredSubagentFactory",
]
