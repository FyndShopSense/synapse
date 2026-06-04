from .model_manager import ModelManager, ModelProvider, get_openai_model, get_model
from .duckduckgo_service import DuckDuckGoSearcher, WebContentFetcher

__all__ = [
    "ModelManager",
    "ModelProvider",
    "get_openai_model",
    "get_model",
    "DuckDuckGoSearcher",
    "WebContentFetcher",
    "MCPService",
]


def __getattr__(name: str):
    """Lazy-load MCPService so optional langchain_mcp_adapters is not required at import."""
    if name == "MCPService":
        from .mcp_service import MCPService

        return MCPService
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
