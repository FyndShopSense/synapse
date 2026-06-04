"""OpenAI connector implementation."""

from typing import Any, Dict, Optional, List
from openai import AsyncOpenAI
from pydantic import BaseModel

from .base_connector import BaseLLMConnector


class OpenAIConnector(BaseLLMConnector):
    """Connector for OpenAI API operations."""

    def __init__(self, api_key: str, **kwargs):
        """Initialize the OpenAI connector.
        
        Args:
            api_key (str): OpenAI API key
            **kwargs: Additional configuration parameters
        """
        super().__init__(**kwargs)
        self.api_key = api_key

    async def connect(self, **kwargs) -> bool:
        """Connect to OpenAI API.
        
        Args:
            **kwargs: Additional connection parameters
            
        Returns:
            bool: True if connection successful
            
        Raises:
            Exception: If connection fails
        """
        try:
            self.client = AsyncOpenAI(api_key=self.api_key)
            return True
        except Exception as e:
            raise Exception(f"Failed to connect to OpenAI: {str(e)}")

    async def verify_credentials(self, **kwargs) -> bool:
        """Verify OpenAI API credentials.
        
        Args:
            **kwargs: Additional verification parameters
            
        Returns:
            bool: True if credentials are valid, False otherwise
        """
        try:
            if not self.client:
                await self.connect()
            
            # Test the API with a simple request
            response = await self.client.models.list()
            return True
        except Exception:
            return False

    async def create_completion(
        self, 
        model: str, 
        messages: List[Dict[str, Any]], 
        web_search_options: Optional[Dict] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Create a chat completion using OpenAI API.
        
        Args:
            model (str): The model to use for completion
            messages (List[Dict[str, Any]]): List of message dictionaries
            web_search_options (Dict, optional): Web search options for models that support it
            **kwargs: Additional parameters for the completion request
            
        Returns:
            Dict[str, Any]: The completion response
            
        Raises:
            Exception: If completion creation fails
        """
        if not self.client:
            await self.connect()
        
        try:
            completion_params = {
                "model": model,
                "messages": messages,
                **kwargs
            }
            
            if web_search_options:
                completion_params["web_search_options"] = web_search_options
            
            response = await self.client.chat.completions.create(**completion_params)
            
            return {
                "content": response.choices[0].message.content,
                "model": response.model,
                "usage": response.usage.dict() if response.usage else None,
                "finish_reason": response.choices[0].finish_reason
            }
        except Exception as e:
            raise Exception(f"Error creating completion: {str(e)}")

    async def create_structured_completion(
        self,
        model: str,
        messages: List[Dict[str, Any]],
        response_format: Any,
        web_search_options: Optional[Dict] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Create a structured chat completion using OpenAI API with Pydantic models.
        
        Args:
            model (str): The model to use for completion
            messages (List[Dict[str, Any]]): List of message dictionaries
            response_format (Any): Pydantic model class for structured output
            web_search_options (Dict, optional): Web search options for models that support it
            **kwargs: Additional parameters for the completion request
            
        Returns:
            Dict[str, Any]: The completion response with parsed structured data
            
        Raises:
            Exception: If structured completion creation fails
        """
        if not self.client:
            await self.connect()
        
        try:
            completion_params = {
                "model": model,
                "messages": messages,
                "response_format": response_format,
                **kwargs
            }
            
            if web_search_options:
                completion_params["web_search_options"] = web_search_options
            
            response = await self.client.beta.chat.completions.parse(**completion_params)
            
            return {
                "data": response.choices[0].message.parsed,
                "model": response.model,
                "usage": response.usage.dict() if response.usage else None,
                "finish_reason": response.choices[0].finish_reason
            }
        except Exception as e:
            raise Exception(f"Error creating structured completion: {str(e)}")

    async def close(self):
        """Close the OpenAI client connection."""
        if hasattr(self, 'client') and self.client:
            await self.client.close()
        await super().close() 