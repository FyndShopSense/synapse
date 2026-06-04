from typing import Dict, Any, Optional
from .base_stream import BaseStreamResponseHandler


class OpenAIStreamHandler(BaseStreamResponseHandler):
    """Stream response handler specifically for OpenAI models."""
    
    def __init__(self, name: str = None):
        """
        Initialize the OpenAI stream response handler.
        
        Args:
            name: Name of the agent/provider for identification
        """
        super().__init__(name or "openai_agent")
    
    def extract_content(self, event: Dict[str, Any]) -> Optional[str]:
        """
        Extract content from OpenAI streaming event data.
        
        OpenAI events typically have structure:
        event["data"]["chunk"].content
        
        Args:
            event: The streaming event data from OpenAI
            
        Returns:
            The extracted content string, or None if no content found
        """
        try:
            chunk = event.get("data", {}).get("chunk")
            if chunk and hasattr(chunk, 'content'):
                return chunk.content if chunk.content else ""
            return None
        except (KeyError, AttributeError, TypeError):
            return None
