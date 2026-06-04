from typing import Dict, Any, Optional, Union
from .base_stream import BaseStreamResponseHandler
from .openai_stream import OpenAIStreamHandler
from .anthropic_stream import AnthropicStreamHandler


class StreamHandlerFactory:
    """Factory class for creating appropriate stream handlers based on provider/model."""
    
    # Map of model names to their providers
    MODEL_PROVIDERS = {
        # OpenAI models
        "gpt-4o": "openai",
        "gpt-4o-mini": "openai", 
        "gpt-o1-mini": "openai",
        "gpt-o1-preview": "openai",
        "gpt-o1": "openai",
        "gpt-4": "openai",
        "gpt-4-turbo": "openai",
        "gpt-3.5-turbo": "openai",
        "gpt-4.1": "openai",
        "gpt-5.1": "openai",
        "gpt-5.2": "openai",
        # Anthropic models
        "claude-sonnet-4-20250514": "anthropic",
        "claude-3-7-sonnet-20250219": "anthropic",
        "claude-3-5-sonnet-20240620": "anthropic",
        "claude-3-opus-20240229": "anthropic",
        "claude-3-sonnet": "anthropic",
        "claude-3-haiku": "anthropic",
        "claude-2": "anthropic",
        "claude-opus-4-5": "anthropic",
        "claude-opus-4-6": "anthropic"
    }
    
    @classmethod
    def create_handler(
        cls, 
        model_name: Optional[str] = None, 
        provider: Optional[str] = None,
        name: Optional[str] = None
    ) -> BaseStreamResponseHandler:
        """
        Create an appropriate stream handler based on model or provider.
        
        Args:
            model_name: The model name (e.g., "gpt-4o", "claude-3-5-sonnet-20240620")
            provider: The provider name (e.g., "openai", "anthropic")
            name: Custom name for the handler
            
        Returns:
            An instance of the appropriate stream handler
            
        Raises:
            ValueError: If unable to determine provider from inputs
        """
        if not provider and model_name:
            provider = cls.MODEL_PROVIDERS.get(model_name)

        if not provider:
            provider = "openai"

        if provider.lower() == "anthropic":
            return AnthropicStreamHandler(name)
        elif provider.lower() == "openai":
            return OpenAIStreamHandler(name)
        else:
            return OpenAIStreamHandler(name)
    
    @classmethod
    def get_provider_from_model(cls, model_name: str) -> str:
        """
        Get the provider name for a given model.
        
        Args:
            model_name: The model name
            
        Returns:
            The provider name ("openai", "anthropic", etc.)
        """
        return cls.MODEL_PROVIDERS.get(model_name, "openai")
    
    @classmethod
    def add_model_mapping(cls, model_name: str, provider: str):
        """
        Add a new model-to-provider mapping.
        
        Args:
            model_name: The model name
            provider: The provider name
        """
        cls.MODEL_PROVIDERS[model_name] = provider.lower()
    
    @classmethod
    def list_supported_models(cls) -> Dict[str, list]:
        """
        List all supported models by provider.
        
        Returns:
            Dictionary with provider names as keys and lists of models as values
        """
        result = {}
        for model, provider in cls.MODEL_PROVIDERS.items():
            if provider not in result:
                result[provider] = []
            result[provider].append(model)
        return result 