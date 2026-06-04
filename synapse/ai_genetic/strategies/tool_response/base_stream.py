import json
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional


class BaseStreamResponseHandler(ABC):
    """Base class for handling streaming responses from different AI providers."""
    
    def __init__(self, name: str = None):
        """
        Initialize the base stream response handler.
        
        Args:
            name: Name of the agent/provider for identification
        """
        self.name = name or "unknown"
        self.is_sub_agent_streaming = False
    
    @abstractmethod
    def extract_content(self, event: Dict[str, Any]) -> Optional[str]:
        """
        Extract content from the streaming event data.
        
        Args:
            event: The streaming event data
            
        Returns:
            The extracted content string, or None if no content found
        """
        pass

    def handle_stream_event(self, event: Dict[str, Any], agents: Dict[str, Any] = None) -> str | None:
        """
        Handle a streaming event and return formatted response.

        Args:
            event: The streaming event data
            agents: Dictionary of agents with their respective names

        Returns:
            JSON string response or None if no content to stream
        """
        content = self.extract_content(event)
        if content:
            tags = event.get("tags", [])

            if tags and any(tag in list(agents.keys()) for tag in tags):
                self.is_sub_agent_streaming = True

            if self.is_sub_agent_streaming and tags and any(tag in agents for tag in tags):
                response_type = "streaming"
            else:
                response_type = "supervisor_streaming"

            return json.dumps({
                "message": {},
                "name": self.name,
                "type": response_type,
                "content": content,
                "detail": {}
            })
        return None
    
    def get_provider_name(self) -> str:
        """Get the provider name for this handler."""
        return self.__class__.__name__.replace("StreamHandler", "").lower() 