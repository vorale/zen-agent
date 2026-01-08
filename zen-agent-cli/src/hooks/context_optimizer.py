"""Context Optimization Hook - Automatic message summarization strategy"""

import tiktoken
import json
import time
from pathlib import Path
from typing import Any, Optional
from strands.hooks import HookProvider, BeforeInvocationEvent, AfterInvocationEvent, BeforeToolCallEvent, AfterToolCallEvent
from strands.models import BedrockModel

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


class ContextOptimizerHook(HookProvider):
    """Optimizes context by summarizing message history when token limit exceeded"""
    
    def __init__(
        self,
        max_tokens: int = 80000,
        summarization_enabled: bool = True,
        encoding_name: str = "cl100k_base",
        summarization_model_config: Optional[dict] = None,
        session_manager=None,
        workspace_dir: Optional[Path] = None,
        session_id: Optional[str] = None,
        debug: bool = False
    ):
        self.max_tokens = max_tokens
        self.summarization_enabled = summarization_enabled
        self.encoding = tiktoken.get_encoding(encoding_name)
        self._summarization_count = 0
        self.context_tracker = ContextTracker()
        self.session_manager = session_manager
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
        
        # Initialize separate summarization model if configured
        self.summarization_model = None
        if summarization_model_config and summarization_model_config.get('enabled'):
            valid_params = {'model_id', 'max_tokens', 'temperature', 'top_p', 'stop_sequences', 'streaming'}
            filtered_config = {k: v for k, v in summarization_model_config.items() if k in valid_params}
            self.summarization_model = BedrockModel(**filtered_config)
    
    def register_hooks(self, registry):
        """Register hook callbacks with the registry"""
        registry.add_callback(BeforeInvocationEvent, self.on_before_invocation)
        registry.add_callback(AfterInvocationEvent, self.on_after_invocation)
        registry.add_callback(BeforeToolCallEvent, self.on_before_tool_call)
        registry.add_callback(AfterToolCallEvent, self.on_after_tool_call)
    
    def _estimate_tokens(self, messages: list[dict]) -> int:
        """Estimate token count for messages using comprehensive method (same as ContextTracker)"""
        return self.context_tracker.count_messages_tokens(messages)
    
    def on_before_invocation(self, event: BeforeInvocationEvent) -> None:
        """Check and optimize context before invocation"""
        if self.debug:
            print("🔄 DEBUG: on_before_invocation called")
        
        agent = event.agent
        
        # Clean orphaned tool calls first
        agent.messages = clean_orphaned_tool_calls(agent.messages)
        
        # Print context size before model call
        if self.debug:
            self.context_tracker.print_context_size(agent.messages, "before model call")
        
        if not self.summarization_enabled:
            if self.debug:
                print("🔄 Summarization disabled")
            return
        
        messages = agent.messages
        
        if not messages:
            if self.debug:
                print("🔄 No messages to summarize")
            return
        
        estimated_tokens = self._estimate_tokens(messages)
        if self.debug:
            print(f"🔄 Token check: {estimated_tokens}/{self.max_tokens} tokens")
        
        if estimated_tokens <= self.max_tokens:
            if self.debug:
                print("🔄 Under token limit, no summarization needed")
            return
        
        print(f"\n📊 Token estimate: {estimated_tokens}/{self.max_tokens}")
        print(f"🔄 Triggering context optimization...")
        
        # Find user message indices (preserve user intent)
        user_indices = [
            i for i, msg in enumerate(messages)
            if msg.get("role") == "user"
        ]
        
        if len(user_indices) < 2:
            return
        
        # Find safe summarization boundaries (avoid breaking tool call/result pairs)
        def is_safe_boundary(index):
            """Check if we can safely cut at this index without breaking tool pairs"""
            if index >= len(messages):
                return True
            
            # Look back for any unmatched tool calls
            tool_use_count = 0
            tool_result_count = 0
            
            for i in range(index - 1, -1, -1):
                msg = messages[i]
                content = msg.get("content", [])
                if isinstance(content, list):
                    for block in content:
                        if isinstance(block, dict):
                            if "toolUse" in block:
                                tool_use_count += 1
                            elif "toolResult" in block:
                                tool_result_count += 1
                
                # If we reach a user message and counts match, it's safe
                if msg.get("role") == "user" and tool_use_count == tool_result_count:
                    return True
            
            return tool_use_count == tool_result_count
        
        # Build optimized message list - keep first user message and recent messages
        new_messages = [messages[user_indices[0]]]  # First user message
        
        # Keep only last 2 user interactions to be safe
        recent_start = user_indices[-2] if len(user_indices) >= 2 else user_indices[-1]
        
        # Find safe boundary for recent_start
        while recent_start > user_indices[0] + 1 and not is_safe_boundary(recent_start):
            recent_start -= 1
        
        # Summarize middle section only if there's content to summarize
        middle_messages = messages[user_indices[0] + 1:recent_start]
        if middle_messages and is_safe_boundary(recent_start):
            summary = self._create_summary(middle_messages)
            new_messages.append({
                "role": "user", 
                "content": [{"text": f"[Previous Conversation Summary]\n\n{summary}"}]
            })
        
        # Add recent messages
        new_messages.extend(messages[recent_start:])
        
        # Update agent messages
        agent.messages[:] = new_messages
        self._summarization_count += 1
        
        new_tokens = self._estimate_tokens(new_messages)
        if self.debug:
            print(f"✓ Optimization complete: {estimated_tokens} → {new_tokens} tokens")
            print(f"  Kept: first message + summary + {len(messages) - recent_start} recent messages\n")
    
    def _create_summary(self, messages: list[dict]) -> str:
        """Create concise summary of messages using dedicated summarization model if available"""
        
        # If we have a dedicated summarization model, use it for AI-powered summarization
        if self.summarization_model:
            try:
                # Prepare messages for summarization
                content_parts = []
                for msg in messages:
                    role = msg.get("role", "")
                    content = self._extract_content(msg)
                    if content:
                        content_parts.append(f"{role.title()}: {content}")
                
                conversation_text = "\n\n".join(content_parts)
                
                summarization_prompt = f"""Please provide a concise summary of this conversation segment, focusing on:
- Key topics discussed
- Important decisions or conclusions
- Technical details or code changes
- Any unresolved issues

Conversation:
{conversation_text}

Summary:"""

                # Use the dedicated summarization model (synchronous call for now)
                import asyncio
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If in async context, use simple summarization
                    return self._simple_summarize(messages)
                else:
                    response = loop.run_until_complete(self.summarization_model(summarization_prompt))
                    return response.strip()
                    
            except Exception as e:
                print(f"AI summarization failed, using fallback: {e}")
                return self._simple_summarize(messages)
        
        # Fallback to simple rule-based summarization
        return self._simple_summarize(messages)
    
    def _simple_summarize(self, messages: list[dict]) -> str:
        """Simple rule-based summarization"""
        summary_parts = []
        
        for msg in messages:
            role = msg.get("role")
            content = msg.get("content", [])
            
            if role == "assistant":
                # Extract text from content blocks
                text_parts = []
                tool_uses = []
                
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict):
                        if "text" in block:
                            text_parts.append(block["text"][:200])
                        elif "toolUse" in block:
                            tool_uses.append(block["toolUse"].get("name", "unknown"))
                
                if text_parts:
                    summary_parts.append(f"Assistant: {' '.join(text_parts)}...")
                if tool_uses:
                    summary_parts.append(f"  → Tools: {', '.join(tool_uses)}")
            
            elif role == "user":
                # Extract text from user messages
                text_parts = []
                for block in content if isinstance(content, list) else []:
                    if isinstance(block, dict) and "text" in block:
                        text_parts.append(block["text"][:150])
                
                if text_parts:
                    summary_parts.append(f"User: {' '.join(text_parts)}...")
        
        return "\n".join(summary_parts) if summary_parts else "No significant activity"
    
    def _extract_content(self, message: dict) -> str:
        """Extract text content from message"""
        content = message.get("content", "")
        if isinstance(content, str):
            return content
        elif isinstance(content, list):
            text_parts = []
            for item in content:
                if isinstance(item, dict) and "text" in item:
                    text_parts.append(item["text"])
            return " ".join(text_parts)
        return ""
    
    def auto_save_session(self, messages: list) -> None:
        """Auto-save session with enhanced message metadata"""
        if not self.workspace_dir or not messages:
            return
        
        try:
            if self.debug:
                print(f"🔄 Auto-saving to session {self.current_session_id}...")
            # Enhance messages with token counts and classifications
            enhanced_messages = self.message_classifier.enhance_messages(messages)
            
            session_data = {
                "session_id": self.current_session_id,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                "messages": enhanced_messages,
                "total_messages": len(enhanced_messages),
                "total_tokens": sum(msg.get("token", 0) for msg in enhanced_messages)
            }
            
            session_file = self.sessions_dir / f"session_{self.current_session_id}.json"
            with open(session_file, 'w', encoding='utf-8') as f:
                json.dump(session_data, f, indent=2, ensure_ascii=False)
            
            if self.debug:
                print(f"✓ Auto-saved {len(enhanced_messages)} messages")
                
        except Exception as e:
            print(f"🔄 Auto-save failed: {e}")

    def on_after_invocation(self, event: AfterInvocationEvent) -> None:
        """Track context size after model response and auto-save"""
        if self.debug:
            self.context_tracker.print_context_size(event.agent.messages, "after model response")
        
        # Auto-save session after each interaction
        self.auto_save_session(event.agent.messages)
        self._auto_save(event.agent.messages)
    
    def on_before_tool_call(self, event: BeforeToolCallEvent) -> None:
        """Track context size before tool call and log tool input"""
        self.context_tracker.print_context_size(event.agent.messages, f"before tool: {event.tool_use.get('name', 'unknown')}")
        
        # Log tool input
        tool_name = event.tool_use.get('name', 'unknown')
        print(f"🔧 Tool: {tool_name}")
        if 'input' in event.tool_use:
            print(f"   Input: {event.tool_use['input']}")
    
    def on_after_tool_call(self, event: AfterToolCallEvent) -> None:
        """Track context size after tool call, log tool output, and auto-save"""
        tool_name = event.tool_use.get('name', 'unknown')
        self.context_tracker.print_context_size(event.agent.messages, f"after tool: {tool_name}")
        
        # Log tool output
        if hasattr(event, 'result') and event.result:
            result_preview = str(event.result)[:200]
            if len(str(event.result)) > 200:
                result_preview += "..."
            print(f"   Output: {result_preview}")
        
        self._auto_save(event.agent.messages)
    
    def _auto_save(self, messages):
        """Auto-save session if session manager is available"""
        if self.session_manager and messages:
            try:
                self.session_manager.save_session(messages)
            except Exception as e:
                # Silent fail for auto-save to not interrupt conversation
                pass
    
    @property
    def stats(self) -> dict:
        """Get optimization statistics"""
        return {
            "summarization_count": self._summarization_count,
            "max_tokens": self.max_tokens,
            "enabled": self.summarization_enabled
        }
