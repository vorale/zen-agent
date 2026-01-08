"""Registry for pre-configured subagents.

Manages loaded configs and provides lookup functionality.
"""

import logging
import time
from pathlib import Path
from typing import Dict, List, Optional, Any

from .config_loader import SubagentConfig, load_preconfigured_subagents

logger = logging.getLogger(__name__)


class PreconfiguredSubagentRegistry:
    """Registry for managing pre-configured subagents."""
    
    def __init__(self, workspace_dir: Path):
        self.workspace_dir = workspace_dir
        self._configs: Dict[str, SubagentConfig] = {}
        self._agent_status: Dict[str, Dict[str, Any]] = {}
        self._last_reload: float = 0
        
    def load(self) -> int:
        """Load all pre-configured subagents from workspace.
        
        Returns:
            Number of subagents loaded
        """
        self._configs = load_preconfigured_subagents(self.workspace_dir)
        self._last_reload = time.time()
        
        # Initialize status for each agent
        for name in self._configs:
            self._agent_status[name] = {
                "status": "AVAILABLE",
                "last_run": None,
                "run_count": 0,
            }
        
        return len(self._configs)
    
    def reload(self) -> int:
        """Reload configs from disk.
        
        Returns:
            Number of subagents loaded
        """
        return self.load()
    
    def get(self, name: str) -> Optional[SubagentConfig]:
        """Get a subagent config by name.
        
        Args:
            name: Subagent name
            
        Returns:
            SubagentConfig if found, None otherwise
        """
        return self._configs.get(name)
    
    def list_names(self) -> List[str]:
        """Get list of all registered subagent names.
        
        Returns:
            List of subagent names
        """
        return list(self._configs.keys())
    
    def list_all(self) -> Dict[str, SubagentConfig]:
        """Get all registered subagent configs.
        
        Returns:
            Dictionary of name -> SubagentConfig
        """
        return self._configs.copy()
    
    def exists(self, name: str) -> bool:
        """Check if a subagent exists.
        
        Args:
            name: Subagent name
            
        Returns:
            True if exists, False otherwise
        """
        return name in self._configs
    
    def get_status(self, name: Optional[str] = None) -> Dict[str, Any]:
        """Get status of subagent(s).
        
        Args:
            name: Optional specific subagent name
            
        Returns:
            Status dict for one or all subagents
        """
        if name:
            return self._agent_status.get(name, {})
        return self._agent_status.copy()
    
    def update_status(self, name: str, status: str, **kwargs):
        """Update status of a subagent.
        
        Args:
            name: Subagent name
            status: New status string
            **kwargs: Additional status fields
        """
        if name not in self._agent_status:
            self._agent_status[name] = {}
        
        self._agent_status[name]["status"] = status
        self._agent_status[name].update(kwargs)
        
        if status == "COMPLETED" or status == "FAILED":
            self._agent_status[name]["last_run"] = time.time()
            self._agent_status[name]["run_count"] = \
                self._agent_status[name].get("run_count", 0) + 1
    
    def format_list(self) -> str:
        """Format subagent list for display.
        
        Returns:
            Formatted string listing all subagents
        """
        if not self._configs:
            return "No pre-configured subagents found."
        
        lines = ["Pre-configured Subagents:"]
        for name, config in self._configs.items():
            status = self._agent_status.get(name, {}).get("status", "UNKNOWN")
            desc = config.description or config.system_prompt[:50] + "..." \
                if len(config.system_prompt) > 50 else config.system_prompt
            
            lines.append(f"  - {name}: {desc} [{status}]")
            
            # Show tools if any
            if config.tools:
                tools_str = ", ".join(config.tools[:5])
                if len(config.tools) > 5:
                    tools_str += f" (+{len(config.tools) - 5} more)"
                lines.append(f"      Tools: {tools_str}")
        
        return "\n".join(lines)
