"""Message classifier for categorizing conversation content"""

import re
import tiktoken
from typing import Dict, Any, List


class MessageClassifier:
    """Classifies messages into categories: code, log, document, default"""
    
    def __init__(self, encoding_name: str = "cl100k_base"):
        self.encoding = tiktoken.get_encoding(encoding_name)
        
        # Patterns for classification
        self.code_patterns = [
            r'```[\s\S]*?```',  # Code blocks
            r'`[^`]+`',  # Inline code
            r'def\s+\w+\s*\(',  # Function definitions
            r'class\s+\w+\s*[:\(]',  # Class definitions
            r'import\s+\w+',  # Import statements
            r'from\s+\w+\s+import',  # From imports
            r'\w+\s*=\s*["\'].*["\']',  # Variable assignments
        ]
        
        self.log_patterns = [
            r'📊\s*Context:',  # Context logs
            r'🔄\s*(DEBUG|Token check|Under token limit)',  # Debug logs
            r'✓\s*(Optimization complete|Compacted)',  # Success logs
            r'⚠️\s*Error:',  # Error logs
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',  # Timestamps
        ]
        
        self.document_patterns = [
            r'^#\s+',  # Headers
            r'^\*\s+',  # Bullet points
            r'^\d+\.\s+',  # Numbered lists
            r'\*\*[^*]+\*\*',  # Bold text
            r'_[^_]+_',  # Italic text
        ]
    
    def classify_message(self, message: Dict[str, Any]) -> str:
        """Classify a message into one of four types"""
        content = str(message.get("content", ""))
        
        # Count pattern matches
        code_score = sum(1 for pattern in self.code_patterns if re.search(pattern, content))
        log_score = sum(1 for pattern in self.log_patterns if re.search(pattern, content))
        doc_score = sum(1 for pattern in self.document_patterns if re.search(pattern, content, re.MULTILINE))
        
        # Determine type based on highest score
        if code_score > 0 and code_score >= max(log_score, doc_score):
            return "code"
        elif log_score > 0 and log_score >= max(code_score, doc_score):
            return "log"
        elif doc_score > 0:
            return "document"
        else:
            return "default"
    
    def count_tokens(self, text: str) -> int:
        """Count tokens in text using tiktoken"""
        return len(self.encoding.encode(str(text)))
    
    def enhance_message(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """Add token count and type classification to message"""
        enhanced = message.copy()
        content = str(message.get("content", ""))
        
        enhanced["token"] = self.count_tokens(content)
        enhanced["type"] = self.classify_message(message)
        
        return enhanced
    
    def enhance_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Enhance all messages with token counts and classifications"""
        return [self.enhance_message(msg) for msg in messages]
