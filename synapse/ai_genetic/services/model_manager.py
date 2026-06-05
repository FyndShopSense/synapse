from enum import Enum
from typing import Any, Dict, Optional, Union

from synapse.core.exceptions import (
    ModelNotFoundError,
    ModelProviderNotFoundError,
    APIKeyMissingError,
    ConfigMissingError,
    ModelInitializationError,
)

# Lazy imports to avoid hard dependencies
_ChatOpenAI = None
_ChatAnthropic = None
_ChatAnthropicVertex = None


def _get_openai():
    global _ChatOpenAI
    if _ChatOpenAI is None:
        from langchain_openai import ChatOpenAI
        _ChatOpenAI = ChatOpenAI
    return _ChatOpenAI


def _get_anthropic():
    global _ChatAnthropic
    if _ChatAnthropic is None:
        from langchain_anthropic import ChatAnthropic
        _ChatAnthropic = ChatAnthropic
    return _ChatAnthropic


def _get_anthropic_vertex():
    global _ChatAnthropicVertex
    if _ChatAnthropicVertex is None:
        from langchain_google_vertexai.model_garden import ChatAnthropicVertex
        _ChatAnthropicVertex = ChatAnthropicVertex
    return _ChatAnthropicVertex


class ModelProvider(str, Enum):
    """
    Supported model providers.

    Use these values when passing model_provider to get_model():
        - ModelProvider.OPENAI or "openai"
        - ModelProvider.ANTHROPIC or "anthropic"
        - ModelProvider.ANTHROPIC_VERTEX or "anthropic-vertex"
    """
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    ANTHROPIC_VERTEX = "anthropic-vertex"


class ModelManager:
    """
    Manages different AI models with flexible provider selection.

    Supports two modes:
    1. **Explicit provider** (recommended for new models):
       ```python
       manager.get_model("gpt-6-preview", provider=ModelProvider.OPENAI)
       manager.get_model("claude-opus-4-8", provider="anthropic-vertex")
       ```

    2. **Auto-detect** (backward compatible for known models):
       ```python
       manager.get_model("gpt-4o")  # Auto-detects OpenAI
       manager.get_model("claude-3-5-sonnet-20240620")  # Auto-detects Anthropic
       ```
    """

    # Known models for backward compatibility (auto-detection)
    # New models should use explicit provider instead of adding here
    KNOWN_MODELS = {
        # OpenAI models
        "gpt-4o": ModelProvider.OPENAI,
        "gpt-4o-mini": ModelProvider.OPENAI,
        "gpt-o1-mini": ModelProvider.OPENAI,
        "gpt-o1-preview": ModelProvider.OPENAI,
        "gpt-o1": ModelProvider.OPENAI,
        "gpt-4.1": ModelProvider.OPENAI,
        "gpt-5.1": ModelProvider.OPENAI,
        "gpt-5.2": ModelProvider.OPENAI,
        # Anthropic API models
        "claude-3-5-sonnet-20240620": ModelProvider.ANTHROPIC,
        "claude-3-opus-20240229": ModelProvider.ANTHROPIC,
        "claude-3-7-sonnet-20250219": ModelProvider.ANTHROPIC,
        "claude-sonnet-4-20250514": ModelProvider.ANTHROPIC,
        # Anthropic Vertex AI models
        "claude-opus-4-5": ModelProvider.ANTHROPIC_VERTEX,
        "claude-opus-4-6": ModelProvider.ANTHROPIC_VERTEX,
    }

    def __init__(
        self,
        openai_api_key: Optional[str] = None,
        anthropic_api_key: Optional[str] = None,
        stream: bool = True,
        **kwargs
    ):
        """
        Initialize ModelManager.

        Args:
            openai_api_key: OpenAI API key
            anthropic_api_key: Anthropic API key
            stream: Enable streaming by default
            **kwargs: Additional options:
                - gcp_project_id: GCP project ID for Vertex AI
                - cloud_ml_region: GCP region for Vertex AI
        """
        self.openai_api_key = openai_api_key
        self.anthropic_api_key = anthropic_api_key
        self.stream = stream
        self.project_id = kwargs.get('gcp_project_id')
        self.location = kwargs.get('cloud_ml_region')

    def get_model(
        self,
        model_name: str,
        provider: Optional[Union[str, ModelProvider]] = None,
        **kwargs
    ) -> Any:
        """
        Get configured model instance.

        Args:
            model_name: Model identifier (e.g., "gpt-4o", "claude-opus-4-8")
            provider: Model provider. If None, auto-detects from KNOWN_MODELS.
                     For new/unknown models, provider is required.
                     Values: "openai", "anthropic", "anthropic-vertex" or ModelProvider enum
            **kwargs: Additional model parameters (temperature, etc.)

        Returns:
            Configured LangChain chat model instance

        Raises:
            ValueError: If model not in KNOWN_MODELS and no provider specified
            ValueError: If provider is invalid
            ValueError: If required credentials are missing for the provider

        Examples:
            # Auto-detect for known models
            model = manager.get_model("gpt-4o")

            # Explicit provider for any model
            model = manager.get_model("gpt-6-preview", provider="openai")
            model = manager.get_model("claude-opus-4-8", provider=ModelProvider.ANTHROPIC_VERTEX)
        """
        # Resolve provider
        resolved_provider = self._resolve_provider(model_name, provider)

        # Default parameters
        default_params = {
            "temperature": 0,
            "streaming": self.stream,
        }
        default_params.update(kwargs)

        # Create model based on provider
        if resolved_provider == ModelProvider.OPENAI:
            return self._create_openai_model(model_name, **default_params)
        elif resolved_provider == ModelProvider.ANTHROPIC:
            return self._create_anthropic_model(model_name, **default_params)
        elif resolved_provider == ModelProvider.ANTHROPIC_VERTEX:
            return self._create_anthropic_vertex_model(model_name, **default_params)
        else:
            raise ValueError(f"Unknown provider: {resolved_provider}")

    def _resolve_provider(
        self,
        model_name: str,
        provider: Optional[Union[str, ModelProvider]]
    ) -> ModelProvider:
        """Resolve provider from explicit value or auto-detect."""
        if provider is not None:
            # Explicit provider - convert to enum
            if isinstance(provider, ModelProvider):
                return provider
            try:
                return ModelProvider(provider)
            except ValueError:
                raise ModelProviderNotFoundError(
                    provider,
                    supported_providers=[p.value for p in ModelProvider]
                )

        # Auto-detect from known models
        if model_name in self.KNOWN_MODELS:
            return self.KNOWN_MODELS[model_name]

        # Unknown model without provider
        raise ModelNotFoundError(model_name)

    def _create_openai_model(self, model_name: str, **kwargs) -> Any:
        """Create OpenAI model instance."""
        if not self.openai_api_key:
            raise APIKeyMissingError("openai", "OPENAI_API_KEY")

        try:
            ChatOpenAI = _get_openai()
            return ChatOpenAI(
                model=model_name,
                api_key=self.openai_api_key,
                stream_options={"include_usage": True},
                **kwargs
            )
        except Exception as e:
            raise ModelInitializationError(model_name, str(e), "openai")

    def _create_anthropic_model(self, model_name: str, **kwargs) -> Any:
        """Create Anthropic API model instance."""
        if not self.anthropic_api_key:
            raise APIKeyMissingError("anthropic", "ANTHROPIC_API_KEY")

        try:
            ChatAnthropic = _get_anthropic()
            return ChatAnthropic(
                model=model_name,
                api_key=self.anthropic_api_key,
                **kwargs
            )
        except Exception as e:
            raise ModelInitializationError(model_name, str(e), "anthropic")

    def _create_anthropic_vertex_model(self, model_name: str, **kwargs) -> Any:
        """Create Anthropic Vertex AI model instance."""
        if not self.project_id:
            raise ConfigMissingError("gcp_project_id", "GCP_PROJECT_ID")
        if not self.location:
            raise ConfigMissingError("cloud_ml_region", "CLOUD_ML_REGION")

        try:
            ChatAnthropicVertex = _get_anthropic_vertex()
            return ChatAnthropicVertex(
                project=self.project_id,
                location=self.location,
                model_name=model_name,
                **kwargs
            )
        except Exception as e:
            raise ModelInitializationError(model_name, str(e), "anthropic-vertex")

    def list_models(self) -> Dict[str, list]:
        """List all known models by provider."""
        models_by_provider: Dict[str, list] = {
            ModelProvider.OPENAI.value: [],
            ModelProvider.ANTHROPIC.value: [],
            ModelProvider.ANTHROPIC_VERTEX.value: [],
        }
        for model, provider in self.KNOWN_MODELS.items():
            models_by_provider[provider.value].append(model)
        return models_by_provider

    def list_providers(self) -> list:
        """List all supported providers."""
        return [p.value for p in ModelProvider]


def get_openai_model(api_key: Optional[str] = None):
    """Get configured OpenAI model instance (legacy function)."""
    manager = ModelManager(openai_api_key=api_key)
    return manager.get_model("gpt-4o")


def get_model(model_name: str, provider: Optional[str] = None, **kwargs):
    """
    Get any supported model by name.

    Args:
        model_name: Model identifier
        provider: Optional provider ("openai", "anthropic", "anthropic-vertex")
        **kwargs: Additional config (openai_api_key, anthropic_api_key, etc.)

    Returns:
        Configured model instance
    """
    manager = ModelManager(**kwargs)
    return manager.get_model(model_name, provider=provider, **kwargs)
