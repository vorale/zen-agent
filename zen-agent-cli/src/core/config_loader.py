"""Configuration loader for zen-agent-cli.

This module provides functions for loading and validating configuration
from YAML files. Extracted from cli.py to enable reuse by both the CLI
and the HTTP server.
"""

from pathlib import Path
from typing import Any

import yaml


class ConfigError(Exception):
    """Raised when configuration loading or validation fails."""
    pass


def load_config(config_path: Path | str | None = None) -> dict[str, Any]:
    """Load configuration from a YAML file.
    
    Args:
        config_path: Path to the configuration file. If None, uses the default
                    config path at src/config/config.yaml.
    
    Returns:
        Dictionary containing the parsed configuration.
    
    Raises:
        ConfigError: If the config file is not found or cannot be parsed.
    
    Example:
        >>> config = load_config()
        >>> config['model']['provider']
        'bedrock'
        
        >>> config = load_config(Path('/custom/config.yaml'))
    """
    if config_path is None:
        # Default to the config file in the package
        config_path = Path(__file__).parent.parent / "config" / "config.yaml"
    elif isinstance(config_path, str):
        config_path = Path(config_path)
    
    if not config_path.exists():
        raise ConfigError(f"Configuration file not found: {config_path}")
    
    try:
        with open(config_path, encoding="utf-8") as f:
            config = yaml.safe_load(f)
    except yaml.YAMLError as e:
        raise ConfigError(f"Failed to parse configuration file: {e}") from e
    
    if config is None:
        raise ConfigError(f"Configuration file is empty: {config_path}")
    
    return config


def get_default_config() -> dict[str, Any]:
    """Get the default configuration.
    
    Returns:
        Dictionary containing the default configuration values.
    """
    return {
        "model": {
            "provider": "bedrock",
            "model_id": "us.anthropic.claude-haiku-4-5-20251001-v1:0",
            "max_tokens": 64000,
            "temperature": 0.7,
            "timeout": {
                "connect_timeout": 60,
                "read_timeout": 300,
            },
            "fallback": {
                "enabled": True,
                "model_id": "us.anthropic.claude-sonnet-4-20250514-v1:0",
                "max_retries": 2,
            },
        },
        "agent": {
            "max_steps": 100,
            "system_prompt_path": "system_prompt.md",
        },
        "context": {
            "max_tokens": 10000,
            "optimizer_type": "summarization",
            "token_estimation": "tiktoken",
        },
        "tools": {
            "search_mode": "vgrep",
            "enable_file_tools": True,
            "enable_bash": True,
            "enable_web_search": True,
            "enable_code_analysis": True,
            "enable_subagents": True,
            "subagent_async_default": True,
            "enable_mcp": True,
            "mcp_config_path": "mcp.json",
        },
        "skills": {
            "enabled": True,
            "skills_dir": "./src/skills",
            "progressive_disclosure": True,
        },
        "session": {
            "enabled": True,
            "storage_backend": "file",
            "storage_path": "./workspace/.sessions",
        },
        "observability": {
            "logging_enabled": True,
            "log_level": "INFO",
            "metrics_enabled": True,
            "traces_enabled": True,
            "debug_context": False,
        },
    }


def merge_config(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    """Deep merge two configuration dictionaries.
    
    Args:
        base: The base configuration dictionary.
        override: The override configuration dictionary.
    
    Returns:
        A new dictionary with values from override merged into base.
    
    Example:
        >>> base = {'model': {'provider': 'bedrock', 'max_tokens': 1000}}
        >>> override = {'model': {'max_tokens': 2000}}
        >>> result = merge_config(base, override)
        >>> result['model']['max_tokens']
        2000
        >>> result['model']['provider']
        'bedrock'
    """
    result = base.copy()
    
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_config(result[key], value)
        else:
            result[key] = value
    
    return result
