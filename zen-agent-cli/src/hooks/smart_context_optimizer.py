"""Smart Context Optimizer - Uses message classification for selective trimming"""

import tiktoken
import json
import time
from pathlib import Path
from typing import Any, Optional, List, Dict
from strands.hooks import HookProvider, BeforeInvocationEvent, AfterInvocationEvent

from ..context_tracker import ContextTracker
from ..message_classifier import MessageClassifier


def clean_orphaned_tool_calls(messages: list) -> list:
    """Remove orphaned toolUse and toolResult blocks to maintain proper pairing"""
    if not messages:
        return messages
    
    # Collect all toolUse IDs and toolResult IDs
    tool_use_ids = set()
    tool_result_ids = set()
    
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if "toolUse" in block:
                        tool_use_ids.add(block["toolUse"]["toolUseId"])
                    elif "toolResult" in block:
                        tool_result_ids.add(block["toolResult"]["toolUseId"])
    
    # Find properly paired tool calls
    paired_ids = tool_use_ids & tool_result_ids
    
    cleaned_messages = []
    
    for msg in messages:
        content = msg.get("content", [])
        if isinstance(content, list):
            cleaned_content = []
            for block in content:
                if isinstance(block, dict):
                    if "toolUse" in block:
                        tool_use_id = block["toolUse"]["toolUseId"]
                        if tool_use_id in paired_ids:
                            cleaned_content.append(block)
                    elif "toolResult" in block:
                        tool_use_id = block["toolResult"]["toolUseId"]
                        if tool_use_id in paired_ids:
                            cleaned_content.append(block)
                    else:
                        cleaned_content.append(block)
                else:
                    cleaned_content.append(block)
            
            # Keep message if it has content after cleaning
            if cleaned_content:
                cleaned_msg = msg.copy()
                cleaned_msg["content"] = cleaned_content
                cleaned_messages.append(cleaned_msg)
        else:
            cleaned_messages.append(msg)
    
    return cleaned_messages


class SmartContextOptimizerHook(HookProvider):
    """Smart context optimizer using message classification for selective trimming"""
    
    def __init__(
        self,
        max_tokens: int = 80000,
        optimization_enabled: bool = True,
        encoding_name: str = "cl100k_base",
        workspace_dir: Optional[Path] = None,
        session_id: Optional[str] = None,
        debug: bool = False
    ):
        self.max_tokens = max_tokens
        self.optimization_enabled = optimization_enabled
        self.encoding = tiktoken.get_encoding(encoding_name)
        self.context_tracker = ContextTracker()
        self.message_classifier = MessageClassifier(encoding_name)
        self.workspace_dir = workspace_dir
        self.debug = debug
        
        # Auto-save setup
        if workspace_dir:
            self.sessions_dir = workspace_dir / ".sessions"
            self.sessions_dir.mkdir(exist_ok=True)
            
            # Use provided session_id or create new one
            self.current_session_id = session_id or str(int(time.time() * 1000))
            self.current_session_id = str(int(time.time() * 1000))
    
    def register_hooks(self, registry):
        """Register hook callbacks with the registry"""
        registry.add_callback(BeforeInvocationEvent, self.on_before_invocation)
        registry.add_callback(AfterInvocationEvent, self.on_after_invocation)
    
    def trim_content(self, content: str, msg_type: str, token_count: int) -> str:
        """Trim content based on type and token count"""
        if token_count <= 100:
            return content
        
        if msg_type in ["code", "log"]:
            # Keep first 200 and last 200 characters with "..." in between
            if len(content) > 400:
                return content[:200] + "..." + content[-200:]
        elif msg_type == "default":
            # Keep only first 200 characters
            if len(content) > 200:
                return content[:200] + "..."
        
        return content
    
    def optimize_message_content(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Optimize a single message's content while preserving tool calls"""
        optimized = message.copy()
        content = message.get("content")
        
        if isinstance(content, str):
            # Simple string content
            enhanced_msg = self.message_classifier.enhance_message(message)
            msg_type = enhanced_msg.get("type", "default")
            token_count = enhanced_msg.get("token", 0)
            
            optimized["content"] = self.trim_content(content, msg_type, token_count)
            
        elif isinstance(content, list):
            # Complex content with potential tool calls
            optimized_content = []
            
            for block in content:
                if isinstance(block, dict):
                    if "toolUse" in block or "toolResult" in block:
                        # Preserve tool calls unchanged
                        optimized_content.append(block)
                    elif "text" in block:
                        # Optimize text blocks
                        text_content = block["text"]
                        fake_msg = {"content": text_content}
                        enhanced = self.message_classifier.enhance_message(fake_msg)
                        
                        optimized_block = block.copy()
                        optimized_block["text"] = self.trim_content(
                            text_content, 
                            enhanced.get("type", "default"),
                            enhanced.get("token", 0)
                        )
                        optimized_content.append(optimized_block)
                    else:
                        optimized_content.append(block)
                else:
                    optimized_content.append(block)
            
            optimized["content"] = optimized_content
        
        return optimized
    
    def _estimate_tokens(self, messages: List[Dict[str, Any]]) -> int:
        """Estimate token count for messages using comprehensive method (same as ContextTracker)"""
        return self.context_tracker.count_messages_tokens(messages)
    
    def auto_save_session(self, messages: list) -> None:
        """Auto-save session with enhanced message metadata"""
        if not self.workspace_dir or not messages:
            if self.debug: print("🔄 Auto-save skipped: no workspace_dir or no messages")
            return
        
        try:
            # Import DEBUG_MODE from CLI
            try:
                from ..cli import DEBUG_MODE
            except ImportError:
                DEBUG_MODE = False
                
            if self.debug:
                print(f"🔄 Auto-saving to session {self.current_session_id}...")
                print(f"🔄 Workspace dir: {self.workspace_dir}")
                print(f"🔄 Sessions dir: {self.sessions_dir}")
                print(f"🔄 Message count: {len(messages)}")
                
            enhanced_messages = self.message_classifier.enhance_messages(messages)
            if self.debug:
                print(f"🔄 Enhanced {len(enhanced_messages)} messages")
            
            session_data = {
                "session_id": self.current_session_id,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "messages": enhanced_messages,
                "total_messages": len(enhanced_messages),
                "total_tokens": sum(msg.get("token", 0) for msg in enhanced_messages)
            }
            
            session_file = self.sessions_dir / f"session_{self.current_session_id}.json"
            if self.debug:
                print(f"🔄 Writing to: {session_file}")
            
            with open(session_file, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
            
            if self.debug:
                print(f"✓ Auto-saved {len(enhanced_messages)} messages to {session_file}")
                
        except Exception as e:
            import traceback
            if self.debug:
                print(f"🔄 Auto-save failed: {e}")
                print(f"🔄 Traceback: {traceback.format_exc()}")
    
    def on_before_invocation(self, event: BeforeInvocationEvent) -> None:
        """Smart context optimization before invocation"""
        # Import DEBUG_MODE from CLI
        try:
            from ..cli import DEBUG_MODE
        except ImportError:
            DEBUG_MODE = False
            
        if DEBUG_MODE:
            if self.debug: print("🔄 DEBUG: SmartContextOptimizer on_before_invocation called")
        
        agent = event.agent
        
        # Clean orphaned tool calls first
        agent.messages = clean_orphaned_tool_calls(agent.messages)
        
        # Print context size before optimization
        self.context_tracker.print_context_size(agent.messages, "before model call")
        
        if not self.optimization_enabled:
            if DEBUG_MODE:
                if self.debug: print("🔄 Smart optimization disabled")
            return
        
        messages = agent.messages
        if not messages:
            if DEBUG_MODE:
                if self.debug: print("🔄 No messages to optimize")
            return
        
        estimated_tokens = self._estimate_tokens(messages)
        if self.debug: print(f"🔄 Token check: {estimated_tokens}/{self.max_tokens} tokens")
        
        if estimated_tokens <= self.max_tokens:
            if DEBUG_MODE:
                if self.debug: print("🔄 Under token limit, no optimization needed")
            return
        
        print(f"\n📊 Token estimate: {estimated_tokens}/{self.max_tokens}")
        print(f"🔄 Triggering smart context optimization...")
        
        # Apply smart optimization to all messages
        optimized_messages = []
        for msg in messages:
            optimized_msg = self.optimize_message_content(msg)
            optimized_messages.append(optimized_msg)
        
        # Update agent messages
        agent.messages[:] = optimized_messages
        
        # Calculate new token count
        new_tokens = self._estimate_tokens(agent.messages)
        if self.debug: print(f"✓ Smart optimization complete: {estimated_tokens} → {new_tokens} tokens")
    
    def on_after_invocation(self, event: AfterInvocationEvent) -> None:
        """Track context size after model response and auto-save"""
        self.context_tracker.print_context_size(event.agent.messages, "after model response")
        
        # Auto-save session after each interaction
        self.auto_save_session(event.agent.messages)
