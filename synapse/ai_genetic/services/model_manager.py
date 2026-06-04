from typing import Dict, Any, Optional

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


class ModelManager:
    """Manages different AI models (OpenAI and Claude) with name-based selection."""

    def __init__(self, openai_api_key: Optional[str] = None, anthropic_api_key: Optional[str] = None,
                 stream: bool = True, **kwargs):
        self.openai_api_key = openai_api_key
        self.anthropic_api_key = anthropic_api_key
        self.stream = stream
        self.project_id = kwargs.get('gcp_project_id')
        self.location = kwargs.get('cloud_ml_region')

        self.supported_models = {
            # OpenAI models
            "gpt-4o": "openai",
            "gpt-4o-mini": "openai",
            "gpt-o1-mini": "openai",
            "gpt-o1-preview": "openai",
            "gpt-o1": "openai",
            "gpt-4.1": "openai",
            "gpt-5.1": "openai",
            "gpt-5.2": "openai",
            # Claude models
            "claude-3-5-sonnet-20240620": "anthropic",
            "claude-3-opus-20240229": "anthropic",
            "claude-3-7-sonnet-20250219": "anthropic",
            "claude-sonnet-4-20250514": "anthropic",
            "claude-opus-4-5": "anthropic-vertex",
            "claude-opus-4-6": "anthropic-vertex"
        }

    def get_model(self, model_name: str, **kwargs) -> Any:
        """Get configured model instance based on model name."""
        if model_name not in self.supported_models:
            raise ValueError(
                f"Model '{model_name}' not supported. Available models: {list(self.supported_models.keys())}")

        provider = self.supported_models[model_name]

        # Default parameters - use instance stream setting
        default_params = {
            "temperature": 0,
            "streaming": self.stream,
        }
        default_params.update(kwargs)

        if provider == "openai":
            ChatOpenAI = _get_openai()
            return ChatOpenAI(
                model=model_name,
                api_key=self.openai_api_key,
                stream_options={"include_usage": True},
                **default_params
            )
        elif provider == "anthropic":
            ChatAnthropic = _get_anthropic()
            return ChatAnthropic(
                model=model_name,
                api_key=self.anthropic_api_key,
                **default_params
            )
        elif provider == "anthropic-vertex":
            if self.project_id and self.location:
                ChatAnthropicVertex = _get_anthropic_vertex()
                return ChatAnthropicVertex(
                    project=self.project_id,
                    location=self.location,
                    model_name=model_name,
                    **default_params
                )
            else:
                missing = []
                if not self.project_id:
                    missing.append("gcp_project_id")
                if not self.location:
                    missing.append("cloud_ml_region")
                raise ValueError(
                    f"Missing required parameters for Anthropic Vertex model: {', '.join(missing)}. "
                    f"Both 'gcp_project_id' and 'cloud_ml_region' must be provided."
                )

    def list_models(self) -> Dict[str, list]:
        """List all available models by provider."""
        models_by_provider = {"openai": [], "anthropic": [], "anthropic-vertex": []}
        for model, provider in self.supported_models.items():
            models_by_provider[provider].append(model)
        return models_by_provider


def get_openai_model(api_key: Optional[str] = None):
    """Get configured OpenAI model instance (legacy function)."""
    manager = ModelManager(openai_api_key=api_key)
    return manager.get_model("gpt-4o")


def get_model(model_name: str, **kwargs):
    """Get any supported model by name."""
    manager = ModelManager(**kwargs)
    return manager.get_model(model_name, **kwargs)
