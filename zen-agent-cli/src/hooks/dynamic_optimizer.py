"""Dynamic Optimizer Wrapper - Switches between optimizers at runtime"""

import json
import time
from pathlib import Path
from typing import Any
from strands.hooks import HookProvider, BeforeInvocationEvent, AfterInvocationEvent

from .smart_context_optimizer import SmartContextOptimizerHook
from .context_optimizer import ContextOptimizerHook
from .trimming_optimizer import TrimmingOptimizerHook
from ..context_tracker import ContextTracker
from ..message_classifier import MessageClassifier

class DynamicOptimizerHook(HookProvider):
    """Wrapper that dynamically switches between different optimizers"""
    
    def __init__(self, config: dict, session_manager=None, workspace_dir=".", session_id=""):
        self.config = config
        self.session_manager = session_manager
        self.workspace_dir = workspace_dir
        self.session_id = session_id
        self.debug_context = config.get('observability', {}).get('debug_context', False)
        
        # Initialize message classifier and context tracker for all optimizers
        self.message_classifier = MessageClassifier()
        self.context_tracker = ContextTracker()
        self.sessions_dir = Path(workspace_dir) / ".sessions"
        self.sessions_dir.mkdir(exist_ok=True)
        
        # Convert workspace_dir to Path for consistency
        workspace_path = Path(workspace_dir) if isinstance(workspace_dir, str) else workspace_dir
        
        # Initialize all optimizers with debug flag
        self.optimizers = {
            'smart': SmartContextOptimizerHook(
                max_tokens=config['context'].get('max_tokens', 80000),
                optimization_enabled=True,
                workspace_dir=workspace_path,
                session_id=session_id,
                debug=self.debug_context
            ),
            'summarization': ContextOptimizerHook(
                max_tokens=config['context'].get('max_tokens', 80000),
                summarization_model_config=config['context'].get('summarization_model'),
                session_manager=session_manager,
                workspace_dir=workspace_path,
                session_id=session_id,
                debug=self.debug_context
            ),
            'trimming': TrimmingOptimizerHook(
                max_tokens=config['context'].get('max_tokens', 80000),
                workspace_dir=str(workspace_path),
                session_id=session_id,
                debug=self.debug_context
            )
        }
        
        self.current_optimizer = config['context'].get('optimizer_type', 'summarization')
    
    def register_hooks(self, registry):
        """Register hook callbacks with the registry"""
        from strands.hooks import BeforeInvocationEvent, AfterInvocationEvent, AfterToolCallEvent
        registry.add_callback(BeforeInvocationEvent, self.on_before_invocation)
        registry.add_callback(AfterInvocationEvent, self.on_after_invocation)
        registry.add_callback(AfterToolCallEvent, self.on_after_tool_call)
    
    def switch_optimizer(self, optimizer_type: str) -> bool:
        """Switch to a different optimizer"""
        if optimizer_type in self.optimizers:
            self.current_optimizer = optimizer_type
            self.config['context']['optimizer_type'] = optimizer_type
            return True
        return False
    
    async def on_before_invocation(self, event: BeforeInvocationEvent) -> Any:
        """Delegate to the current optimizer"""
        if self.current_optimizer in self.optimizers:
            optimizer = self.optimizers[self.current_optimizer]
            # Handle both async and sync methods
            result = optimizer.on_before_invocation(event)
            if hasattr(result, '__await__'):
                return await result
            return result
        return None
    
    def on_after_invocation(self, event: AfterInvocationEvent) -> None:
        """Auto-save session after complete invocation (for all optimizers)"""
        if self.debug_context:
            self.context_tracker.print_context_size(event.agent.messages, "after model response")
        
        # Auto-save session with message classification
        self._auto_save_session(event.agent.messages, "invocation complete")
    
    def on_after_tool_call(self, event) -> None:
        """Auto-save session after each tool call (for granular updates)"""
        tool_name = event.tool_use.get('name', 'unknown')
        
        # Auto-save session with message classification after each tool
        self._auto_save_session(event.agent.messages, f"after tool: {tool_name}")
    
    def _auto_save_session(self, messages: list, context: str = "update") -> None:
        """Auto-save session with message classification"""
        if not self.workspace_dir or not messages:
            return
        
        try:
            if self.debug_context:
                print(f"🔄 Auto-saving to session {self.session_id} ({context})...")
            # Enhance messages with token counts and classifications
            enhanced_messages = self.message_classifier.enhance_messages(messages)
            
            session_data = {
                "session_id": self.session_id,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "messages": enhanced_messages,
                "total_messages": len(enhanced_messages),
                "total_tokens": sum(msg.get("token", 0) for msg in enhanced_messages),
                "optimizer_type": self.current_optimizer
            }
            
            session_file = self.sessions_dir / f"session_{self.session_id}.json"
            with open(session_file, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
            
            if self.debug_context:
                print(f"✓ Auto-saved {len(enhanced_messages)} messages ({self.current_optimizer} optimizer)")
            
        except Exception as e:
            print(f"🔄 Auto-save failed: {e}")
