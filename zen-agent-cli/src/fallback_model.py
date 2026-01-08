"""Fallback model wrapper for handling model failures"""
import logging
from typing import Any, Dict, Optional
from botocore.config import Config

from strands.models import BedrockModel


class FallbackModel:
    def __init__(self, primary_config: Dict[str, Any], fallback_config: Optional[Dict[str, Any]] = None):
        # Store original config for model switching
        self.original_config = primary_config.copy()
        self.fallback_config = fallback_config
        
        # Available models
        self.available_models = {
            "sonnet4": "us.anthropic.claude-sonnet-4-20250514-v1:0",
            "sonnet4.5": "us.anthropic.claude-sonnet-4-5-20250929-v1:0", 
            "haiku4.5": "us.anthropic.claude-haiku-4-5-20251001-v1:0"
        }
        
        # Initialize models
        self._init_models(primary_config)
        
        self.logger = logging.getLogger(__name__)
    
    def _init_models(self, primary_config: Dict[str, Any]):
        """Initialize primary and fallback models"""
        # Filter out invalid parameters for BedrockModel
        valid_params = {'model_id', 'max_tokens', 'temperature', 'top_p', 'stop_sequences', 'streaming'}
        primary_filtered = {k: v for k, v in primary_config.items() if k in valid_params}
        
        # Add boto client config for timeout and connection pooling
        if 'timeout' in primary_config:
            timeout_config = primary_config['timeout']
            boto_config = Config(
                connect_timeout=timeout_config.get('connect_timeout', 60),
                read_timeout=timeout_config.get('read_timeout', 300),
                max_pool_connections=10,
                retries={'max_attempts': 5, 'mode': 'adaptive'}
            )
            primary_filtered['boto_client_config'] = boto_config
        
        self.primary_model = BedrockModel(**primary_filtered)
        
        self.fallback_model = None
        self.fallback_enabled = False
        self.max_retries = 2
        
        if self.fallback_config and self.fallback_config.get('enabled'):
            self.fallback_enabled = True
            self.max_retries = self.fallback_config.get('max_retries', 2)
            
            fallback_filtered = primary_filtered.copy()
            fallback_filtered['model_id'] = self.fallback_config['model_id']
            
            self.fallback_model = BedrockModel(**fallback_filtered)
    
    def switch_model(self, model_name: str) -> bool:
        """Switch to a different model"""
        if model_name not in self.available_models:
            return False
        
        new_model_id = self.available_models[model_name]
        new_config = self.original_config.copy()
        new_config['model_id'] = new_model_id
        
        try:
            self._init_models(new_config)
            self.original_config = new_config
            return True
        except Exception as e:
            self.logger.error(f"Failed to switch model: {e}")
            return False
    
    def get_current_model(self) -> str:
        """Get current model name"""
        current_id = self.original_config.get('model_id', '')
        for name, model_id in self.available_models.items():
            if model_id == current_id:
                return name
        return "unknown"
    
    async def __call__(self, *args, **kwargs):
        """Try primary model, fallback on failure"""
        try:
            return await self.primary_model(*args, **kwargs)
        except Exception as e:
            self.logger.warning(f"Primary model failed: {e}")
            
            if not self.fallback_enabled or not self.fallback_model:
                raise
            
            self.logger.info("Attempting fallback model...")
            try:
                return await self.fallback_model(*args, **kwargs)
            except Exception as fallback_error:
                self.logger.error(f"Fallback model also failed: {fallback_error}")
                raise fallback_error
    
    def __getattr__(self, name):
        """Delegate attribute access to primary model"""
        return getattr(self.primary_model, name)
