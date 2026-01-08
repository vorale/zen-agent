"""Configuration routes for zen-agent server.

This module provides endpoints for reading and updating the server
configuration.

Requirements:
- 7.1: Get configuration via GET /config
- 7.2: Update configuration via PATCH /config
- 7.3: Invalid config returns 400
"""

from fastapi import APIRouter, Request

from src.server.errors import InvalidConfigError
from src.server.models import (
    ConfigResponse,
    ConfigUpdateRequest,
    ConfigUpdateResponse,
)

router = APIRouter()


def _get_config_response(config: dict) -> ConfigResponse:
    """Convert internal config dict to ConfigResponse."""
    return ConfigResponse(
        model=config.get("model", {}),
        tools=config.get("tools", {}),
        context=config.get("context", {}),
        session=config.get("session", {}),
    )


def _validate_config_update(update: ConfigUpdateRequest) -> list[str]:
    """Validate configuration update values.
    
    Args:
        update: The configuration update request.
    
    Returns:
        List of validation error messages (empty if valid).
    """
    errors = []
    
    # Validate model config
    if update.model:
        if "temperature" in update.model:
            temp = update.model["temperature"]
            if not isinstance(temp, (int, float)) or temp < 0 or temp > 2:
                errors.append("model.temperature must be a number between 0 and 2")
        
        if "max_tokens" in update.model:
            max_tokens = update.model["max_tokens"]
            if not isinstance(max_tokens, int) or max_tokens < 1:
                errors.append("model.max_tokens must be a positive integer")
        
        if "provider" in update.model:
            provider = update.model["provider"]
            if not isinstance(provider, str) or not provider:
                errors.append("model.provider must be a non-empty string")
        
        if "model_id" in update.model:
            model_id = update.model["model_id"]
            if not isinstance(model_id, str) or not model_id:
                errors.append("model.model_id must be a non-empty string")
    
    # Validate tools config
    if update.tools:
        if "enabled" in update.tools:
            enabled = update.tools["enabled"]
            if not isinstance(enabled, list):
                errors.append("tools.enabled must be a list of strings")
            elif not all(isinstance(t, str) for t in enabled):
                errors.append("tools.enabled must contain only strings")
        
        if "disabled" in update.tools:
            disabled = update.tools["disabled"]
            if not isinstance(disabled, list):
                errors.append("tools.disabled must be a list of strings")
            elif not all(isinstance(t, str) for t in disabled):
                errors.append("tools.disabled must contain only strings")
    
    # Validate context config
    if update.context:
        if "max_history" in update.context:
            max_history = update.context["max_history"]
            if not isinstance(max_history, int) or max_history < 0:
                errors.append("context.max_history must be a non-negative integer")
        
        if "include_system_prompt" in update.context:
            include_system = update.context["include_system_prompt"]
            if not isinstance(include_system, bool):
                errors.append("context.include_system_prompt must be a boolean")
    
    return errors


def _deep_merge(base: dict, update: dict) -> dict:
    """Deep merge update into base dict.
    
    Args:
        base: The base dictionary.
        update: The update dictionary.
    
    Returns:
        Merged dictionary.
    """
    result = base.copy()
    for key, value in update.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


@router.get("", response_model=ConfigResponse)
async def get_config(request: Request) -> ConfigResponse:
    """Get the current server configuration.
    
    Args:
        request: The FastAPI request object.
    
    Returns:
        ConfigResponse with current configuration.
    """
    config = getattr(request.app.state, "config", {})
    return _get_config_response(config)


@router.patch("", response_model=ConfigUpdateResponse)
async def update_config(
    request: Request,
    update: ConfigUpdateRequest,
) -> ConfigUpdateResponse:
    """Update the server configuration.
    
    Performs a partial update (merge) of the configuration.
    
    Args:
        request: The FastAPI request object.
        update: The configuration update request.
    
    Returns:
        ConfigUpdateResponse with updated configuration.
    
    Raises:
        HTTPException: 400 if configuration is invalid.
    """
    # Validate the update
    errors = _validate_config_update(update)
    if errors:
        raise InvalidConfigError(errors)
    
    # Get current config
    current_config = getattr(request.app.state, "config", {})
    
    # Build update dict (only include non-None values)
    update_dict = {}
    if update.model is not None:
        update_dict["model"] = update.model
    if update.tools is not None:
        update_dict["tools"] = update.tools
    if update.context is not None:
        update_dict["context"] = update.context
    
    # Merge configs
    new_config = _deep_merge(current_config, update_dict)
    
    # Update app state
    request.app.state.config = new_config
    
    return ConfigUpdateResponse(
        success=True,
        config=_get_config_response(new_config),
        message="Configuration updated successfully",
    )
