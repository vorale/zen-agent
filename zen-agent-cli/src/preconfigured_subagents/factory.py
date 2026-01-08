"""Factory for creating pre-configured subagent instances.

Creates Strands Agent instances from SubagentConfig.
"""

import logging
import time
from pathlib import Path
from typing import Dict, List, Optional, Any, Callable

from strands import Agent

from .config_loader import SubagentConfig, ModelConfig
from .registry import PreconfiguredSubagentRegistry

logger = logging.getLogger(__name__)


# Tool name to function mapping (populated at runtime)
TOOL_REGISTRY: Dict[str, Callable] = {}


def register_tool(name: str, func: Callable):
    """Register a tool function by name.
    
    Args:
        name: Tool name (e.g., "read_file", "bash")
        func: Tool function
    """
    TOOL_REGISTRY[name] = func
    logger.debug("Registered tool: %s", name)


def get_tool(name: str) -> Optional[Callable]:
    """Get a tool function by name.
    
    Args:
        name: Tool name
        
    Returns:
        Tool function if found, None otherwise
    """
    return TOOL_REGISTRY.get(name)


class PreconfiguredSubagentFactory:
    """Factory for creating pre-configured subagent instances."""
    
    def __init__(
        self,
        registry: PreconfiguredSubagentRegistry,
        base_model: Any,
        workspace_dir: Path,
        all_tools: List[Callable] = None,
    ):
        """Initialize factory.
        
        Args:
            registry: Subagent registry
            base_model: Default model to use (for inherit=True)
            workspace_dir: Workspace directory
            all_tools: List of all available tools
        """
        self.registry = registry
        self.base_model = base_model
        self.workspace_dir = workspace_dir
        self.all_tools = all_tools or []
        
        # Cache created agents
        self._agents: Dict[str, Agent] = {}
        
        # Register all tools by name
        for tool in self.all_tools:
            tool_name = getattr(tool, "__name__", str(tool))
            register_tool(tool_name, tool)
    
    def _create_model(self, model_config: ModelConfig) -> Any:
        """Create a model instance from config.
        
        Args:
            model_config: Model configuration
            
        Returns:
            Model instance
        """
        if model_config.inherit:
            logger.info("Using inherited base model")
            return self.base_model
        
        # Create new model based on provider
        if model_config.provider == "bedrock":
            from strands.models import BedrockModel
            
            model = BedrockModel(
                model_id=model_config.model_id,
                max_tokens=model_config.max_tokens,
                temperature=model_config.temperature,
            )
            logger.info("Created Bedrock model: %s", model_config.model_id)
            return model
        
        elif model_config.provider == "anthropic":
            from strands.models import AnthropicModel
            
            model = AnthropicModel(
                model_id=model_config.model_id,
                max_tokens=model_config.max_tokens,
                temperature=model_config.temperature,
            )
            logger.info("Created Anthropic model: %s", model_config.model_id)
            return model
        
        elif model_config.provider == "openai":
            from strands.models import OpenAIModel
            
            model = OpenAIModel(
                model_id=model_config.model_id,
                max_tokens=model_config.max_tokens,
                temperature=model_config.temperature,
            )
            logger.info("Created OpenAI model: %s", model_config.model_id)
            return model
        
        else:
            logger.warning("Unknown provider %s, using base model", model_config.provider)
            return self.base_model
    
    def _filter_tools(self, tool_names: List[str]) -> List[Callable]:
        """Filter tools by name.
        
        Args:
            tool_names: List of tool names to include
            
        Returns:
            List of tool functions
        """
        if not tool_names:
            # No filter specified, return all tools
            return self.all_tools
        
        filtered = []
        for name in tool_names:
            tool = get_tool(name)
            if tool:
                filtered.append(tool)
            else:
                # Try partial match
                for tool_name, tool_func in TOOL_REGISTRY.items():
                    if name in tool_name or tool_name in name:
                        filtered.append(tool_func)
                        break
                else:
                    logger.warning("Tool not found: %s", name)
        
        logger.info("Filtered %d tools for subagent", len(filtered))
        return filtered
    
    def create_agent(self, name: str) -> Optional[Agent]:
        """Create a subagent instance from config.
        
        Args:
            name: Subagent name
            
        Returns:
            Agent instance if successful, None otherwise
        """
        config = self.registry.get(name)
        if not config:
            logger.error("Subagent config not found: %s", name)
            return None
        
        # Check cache
        if name in self._agents:
            logger.debug("Returning cached agent: %s", name)
            return self._agents[name]
        
        try:
            # Create model
            model = self._create_model(config.model)
            
            # Filter tools
            tools = self._filter_tools(config.tools)
            
            # Create agent
            agent = Agent(
                model=model,
                system_prompt=config.system_prompt,
                tools=tools,
                callback_handler=None,  # Silent output for subagents
            )
            
            # Cache agent
            self._agents[name] = agent
            
            logger.info("Created pre-configured subagent: %s", name)
            return agent
            
        except Exception as e:
            logger.error("Failed to create subagent %s: %s", name, e)
            return None
    
    def get_or_create(self, name: str) -> Optional[Agent]:
        """Get existing agent or create new one.
        
        Args:
            name: Subagent name
            
        Returns:
            Agent instance if successful, None otherwise
        """
        if name in self._agents:
            return self._agents[name]
        return self.create_agent(name)
    
    def clear_cache(self, name: Optional[str] = None):
        """Clear agent cache.
        
        Args:
            name: Optional specific agent to clear, or all if None
        """
        if name:
            self._agents.pop(name, None)
        else:
            self._agents.clear()
