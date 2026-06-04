from typing import Dict, Any, Optional
from .base_stream import BaseStreamResponseHandler


class AnthropicStreamHandler(BaseStreamResponseHandler):
    """Stream response handler specifically for Anthropic models."""
    
    def __init__(self, name: str = None):
        """
        Initialize the Anthropic stream response handler.
        
        Args:
            name: Name of the agent/provider for identification
        """
        super().__init__(name or "anthropic_agent")
    
    def extract_content(self, event: Dict[str, Any]) -> Optional[str]:
        """
        Extract content from Anthropic streaming event data.
        
        Anthropic events may have different structure than OpenAI.
        This method handles the specific structure for Anthropic streaming.
        
        Args:
            event: The streaming event data from Anthropic
            
        Returns:
            The extracted content string, or None if no content found
        """
        try:
            chunk = event.get("data", {}).get("chunk")
            if chunk and hasattr(chunk, 'content'):
                return chunk.content[0].get("text", "") if chunk.content else ""
            return None
            
        except (KeyError, AttributeError, TypeError):
            return None
