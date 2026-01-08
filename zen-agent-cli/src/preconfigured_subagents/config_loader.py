"""Config loader for pre-configured subagents.

Scans .pre-conf-subagents/ directory and loads YAML config files.
"""

import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Any
import yaml

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    """Model configuration for a subagent."""
    provider: str = "bedrock"
    model_id: str = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
    max_tokens: int = 32000
    temperature: float = 0.7
    inherit: bool = False  # If True, use main agent's model


@dataclass
class SubagentConfig:
    """Configuration for a single pre-configured subagent."""
    name: str
    enabled: bool = True
    system_prompt: str = ""
    model: ModelConfig = field(default_factory=ModelConfig)
    timeout: int = 300  # seconds
    async_mode: bool = True
    tools: List[str] = field(default_factory=list)
    mcp_servers: List[str] = field(default_factory=list)
    
    # Metadata
    description: str = ""
    config_path: Optional[Path] = None


def parse_model_config(model_data: Optional[Dict[str, Any]]) -> ModelConfig:
    """Parse model configuration from YAML data."""
    if not model_data:
        return ModelConfig()
    
    return ModelConfig(
        provider=model_data.get("provider", "bedrock"),
        model_id=model_data.get("model_id", "us.anthropic.claude-sonnet-4-5-20250929-v1:0"),
        max_tokens=model_data.get("max_tokens", 32000),
        temperature=model_data.get("temperature", 0.7),
        inherit=model_data.get("inherit", False),
    )


def load_subagent_config(config_path: Path) -> Optional[SubagentConfig]:
    """Load a single subagent config from YAML file.
    
    Args:
        config_path: Path to the YAML config file
        
    Returns:
        SubagentConfig if successful, None if failed
    """
    if not config_path.exists():
        logger.warning("Config file not found: %s", config_path)
        return None
    
    try:
        with open(config_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        if not data:
            logger.warning("Empty config file: %s", config_path)
            return None
        
        # Extract agent name from filename (without .yaml extension)
        agent_name = config_path.stem
        
        config = SubagentConfig(
            name=agent_name,
            enabled=data.get("enabled", True),
            system_prompt=data.get("system_prompt", ""),
            model=parse_model_config(data.get("model")),
            timeout=data.get("timeout", 300),
            async_mode=data.get("async_mode", True),
            tools=data.get("tools", []),
            mcp_servers=data.get("mcp_servers", []),
            description=data.get("description", ""),
            config_path=config_path,
        )
        
        logger.info("Loaded subagent config: %s", agent_name)
        return config
        
    except yaml.YAMLError as e:
        logger.error("YAML parse error in %s: %s", config_path, e)
        return None
    except Exception as e:
        logger.error("Error loading config %s: %s", config_path, e)
        return None


def load_preconfigured_subagents(workspace_dir: Path) -> Dict[str, SubagentConfig]:
    """Load all pre-configured subagents from workspace.
    
    Scans {workspace_dir}/.pre-conf-subagents/ for YAML files.
    
    Args:
        workspace_dir: Workspace root directory
        
    Returns:
        Dictionary mapping agent name to SubagentConfig
    """
    subagents_dir = workspace_dir / ".pre-conf-subagents"
    
    if not subagents_dir.exists():
        logger.debug("No .pre-conf-subagents directory found in %s", workspace_dir)
        return {}
    
    configs: Dict[str, SubagentConfig] = {}
    
    # Scan for YAML files
    for config_file in subagents_dir.glob("*.yaml"):
        config = load_subagent_config(config_file)
        if config and config.enabled:
            configs[config.name] = config
            logger.info("Registered pre-configured subagent: %s", config.name)
    
    # Also check .yml extension
    for config_file in subagents_dir.glob("*.yml"):
        config = load_subagent_config(config_file)
        if config and config.enabled:
            configs[config.name] = config
            logger.info("Registered pre-configured subagent: %s", config.name)
    
    logger.info("Loaded %d pre-configured subagents", len(configs))
    return configs
