"""Trimming Context Optimizer - Simple rule-based content trimming"""

import tiktoken
from typing import Any
from strands.hooks import HookProvider, BeforeInvocationEvent

from ..context_tracker import ContextTracker
from ..message_classifier import MessageClassifier


class TrimmingOptimizerHook(HookProvider):
    """Simple trimming-based context optimization"""
    
    def __init__(self, max_tokens: int = 80000, workspace_dir: str = ".", session_id: str = "", debug: bool = False):
        self.max_tokens = max_tokens
        self.context_tracker = ContextTracker()
        self.message_classifier = MessageClassifier()
        self._optimization_count = 0
        self.debug = debug
        
        try:
            self.encoding = tiktoken.encoding_for_model("gpt-4")
        except:
            self.encoding = tiktoken.get_encoding("cl100k_base")
    
    def _estimate_tokens(self, messages: list) -> int:
        """Estimate token count for messages using comprehensive method (same as ContextTracker)"""
        return self.context_tracker.count_messages_tokens(messages)
    
    async def on_before_invocation(self, event: BeforeInvocationEvent) -> Any:
        """Trim context when token limit exceeded"""
        
        if self.debug:
            print("✂️ DEBUG: Trimming optimizer called")
        
        agent = event.agent
        messages = agent.messages
        
        if not messages:
            return
        
        estimated_tokens = self._estimate_tokens(messages)
        if self.debug:
            print(f"✂️ Token check: {estimated_tokens}/{self.max_tokens} tokens")
        
        # For manual compact, always optimize if we have enough messages
        user_indices = [
            i for i, msg in enumerate(messages)
            if msg.get("role") == "user"
        ]
        
        if len(user_indices) < 2:
            if self.debug:
                print("✂️ Need at least 2 user messages to trim")
            return
        
        # Always trim if we have multiple user messages (for manual compact)
        # or if over token limit
        if estimated_tokens <= self.max_tokens and len(user_indices) >= 2:
            if self.debug:
                print(f"✂️ Forcing trimming optimization for manual compact...")
        elif estimated_tokens > self.max_tokens:
            print(f"\n📊 Token estimate: {estimated_tokens}/{self.max_tokens}")
            print(f"✂️ Triggering trimming optimization...")
        else:
            return
        
        # Keep first user message and last 2 user interactions
        new_messages = [messages[user_indices[0]]]  # First user message
        
        # Find start of recent section (last 2 user interactions)
        recent_start = user_indices[-2] if len(user_indices) >= 2 else user_indices[-1]
        
        # Trim middle section messages
        middle_messages = messages[user_indices[0] + 1:recent_start]
        if middle_messages:
            trimmed_summary = self._trim_messages(middle_messages)
            new_messages.append({
                "role": "user",
                "content": [{"text": f"[Trimmed Content]\n\n{trimmed_summary}"}]
            })
        
        # Add recent messages
        new_messages.extend(messages[recent_start:])
        
        # Update agent messages
        agent.messages[:] = new_messages
        self._optimization_count += 1
        
        new_tokens = self._estimate_tokens(new_messages)
        if self.debug:
            print(f"✓ Trimming complete: {estimated_tokens} → {new_tokens} tokens")
            print(f"  Kept: first message + trimmed content + {len(messages) - recent_start} recent messages\n")
    
    def _trim_messages(self, messages: list[dict]) -> str:
        """Trim messages to essential information only"""
        trimmed_parts = []
        
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", [])
            
            if role == "assistant":
                # Extract and trim text
                text_parts = []
                tool_uses = []
                
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict):
                        if "text" in block:
                            # Trim to first 100 characters
                            text = block["text"][:100]
                            if len(block["text"]) > 100:
                                text += "..."
                            text_parts.append(text)
                        elif "toolUse" in block:
                            tool_uses.append(block["toolUse"].get("name", "unknown"))
                
                if text_parts:
                    trimmed_parts.append(f"Assistant: {' '.join(text_parts)}")
                if tool_uses:
                    trimmed_parts.append(f"Tools used: {', '.join(tool_uses)}")
            
            elif role == "user":
                # Extract and trim user text
                text_parts = []
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict):
                        if "text" in block:
                            # Trim to first 80 characters
                            text = block["text"][:80]
                            if len(block["text"]) > 80:
                                text += "..."
                            text_parts.append(text)
                        elif "toolResult" in block:
                            # Just note that tool result was present
                            text_parts.append("[Tool result]")
                
                if text_parts:
                    trimmed_parts.append(f"User: {' '.join(text_parts)}")
        
        return "\n".join(trimmed_parts) if trimmed_parts else "[No content]"
