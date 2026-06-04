"""Base class for LLM connectors."""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, List


class BaseLLMConnector(ABC):
    """Base class for LLM connectors.
    
    This abstract base class defines the common interface that all LLM connectors
    must implement. It provides a standardized way to interact with different
    LLM providers.
    """

    def __init__(self, **kwargs):
        """Initialize the base LLM connector.
        
        Args:
            **kwargs: Configuration parameters specific to the connector
        """
        self.config = kwargs
        self.client = None

    @abstractmethod
    async def connect(self, **kwargs) -> bool:
        """Connect to the LLM service.
        
        Args:
            **kwargs: Additional connection parameters
            
        Returns:
            bool: True if connection successful, False otherwise
            
        Raises:
            Exception: If connection fails
        """
        pass

    @abstractmethod
    async def verify_credentials(self, **kwargs) -> bool:
        """Verify the credentials for the LLM service.
        
        Args:
            **kwargs: Additional verification parameters
            
        Returns:
            bool: True if credentials are valid, False otherwise
        """
        pass

    @abstractmethod
    async def create_completion(
        self,
        model: str,
        messages: List[Dict[str, Any]],
        **kwargs
    ) -> Dict[str, Any]:
        """Create a completion using the LLM service.
        
        Args:
            model (str): The model to use for completion
            messages (List[Dict[str, Any]]): List of message dictionaries
            **kwargs: Additional parameters for the completion request
            
        Returns:
            Dict[str, Any]: The completion response containing at least:
                - content: The generated text content
                - model: The model used
                - usage: Token usage information (optional)
                - finish_reason: Reason for completion finish (optional)
                
        Raises:
            Exception: If completion creation fails
        """
        pass

    async def create_structured_completion(
        self,
        model: str,
        messages: List[Dict[str, Any]],
        response_format: Any,
        **kwargs
    ) -> Dict[str, Any]:
        """Create a structured completion using the LLM service.
        
        This method provides a default implementation that can be overridden
        by specific connectors that support structured output.
        
        Args:
            model (str): The model to use for completion
            messages (List[Dict[str, Any]]): List of message dictionaries
            response_format (Any): Format specification for structured output
            **kwargs: Additional parameters for the completion request
            
        Returns:
            Dict[str, Any]: The structured completion response
            
        Raises:
            NotImplementedError: If structured completion is not supported
        """
        raise NotImplementedError(
            f"Structured completion not supported by {self.__class__.__name__}"
        )

    async def close(self):
        """Close the connection to the LLM service.
        
        This method should clean up any resources and close connections.
        """
        if self.client:
            self.client = None

    def __enter__(self):
        """Context manager entry."""
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.close()

    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.close() 