"""Context size tracking using tiktoken"""
import tiktoken
import json
from typing import List, Dict, Any


class ContextTracker:
    def __init__(self, model_name: str = "claude-3-5-sonnet-20241022"):
        try:
            self.encoding = tiktoken.encoding_for_model("gpt-4")  # Use GPT-4 encoding as approximation
        except:
            self.encoding = tiktoken.get_encoding("cl100k_base")  # Fallback encoding
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        return len(self.encoding.encode(text))
    
    def count_messages_tokens(self, messages: List[Dict[str, Any]]) -> int:
        """Count total tokens in message list including all content types"""
        total = 0
        
        for msg in messages:
            # Count role
            if 'role' in msg:
                total += self.count_tokens(msg['role'])
            
            # Count content
            content = msg.get('content')
            
            if isinstance(content, str):
                # Simple string content
                total += self.count_tokens(content)
                
            elif isinstance(content, list):
                # Complex content with multiple blocks
                for block in content:
                    if isinstance(block, dict):
                        # Text block
                        if 'text' in block:
                            total += self.count_tokens(block['text'])
                        
                        # Tool use block
                        elif 'toolUse' in block:
                            tool_use = block['toolUse']
                            total += self.count_tokens(tool_use.get('name', ''))
                            # Count tool input as JSON
                            if 'input' in tool_use:
                                total += self.count_tokens(json.dumps(tool_use['input']))
                        
                        # Tool result block
                        elif 'toolResult' in block:
                            tool_result = block['toolResult']
                            # Count result content
                            if 'content' in tool_result:
                                result_content = tool_result['content']
                                if isinstance(result_content, list):
                                    for item in result_content:
                                        if isinstance(item, dict) and 'text' in item:
                                            total += self.count_tokens(item['text'])
                                elif isinstance(result_content, str):
                                    total += self.count_tokens(result_content)
                        
                        # Image block (approximate)
                        elif 'image' in block:
                            # Images are ~85 tokens per tile (rough estimate)
                            total += 85
                    
                    elif isinstance(block, str):
                        # String in list
                        total += self.count_tokens(block)
        
        return total
    
    def print_context_size(self, messages: List[Dict[str, Any]], event_type: str):
        """Print current context size"""
        token_count = self.count_messages_tokens(messages)
        print(f"📊 Context: {token_count:,} tokens ({event_type})")
