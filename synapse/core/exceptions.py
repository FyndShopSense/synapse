"""
Synapse Exception Hierarchy.

Comprehensive error handling for all Synapse operations.
All exceptions inherit from SynapseError for easy catching.

Usage:
    from synapse.core.exceptions import (
        SynapseError,
        ModelNotFoundError,
        APIKeyError,
        # ... etc
    )

    try:
        await service.stream_chat(question, user_data)
    except ModelNotFoundError as e:
        # Handle missing model
    except APIKeyError as e:
        # Handle API key issues
    except SynapseError as e:
        # Catch-all for any Synapse error

Custom Error Handlers:
    from synapse.core.exceptions import ErrorHandler, register_error_handler

    @register_error_handler(MyCustomError)
    def handle_my_error(error: MyCustomError) -> dict:
        return {"code": "MY_ERROR", "message": str(error)}
"""

from typing import Any, Callable, Dict, Optional, Type
from enum import Enum


class ErrorCode(str, Enum):
    """Standard error codes for API responses."""

    # Model errors (1xxx)
    MODEL_NOT_FOUND = "MODEL_NOT_FOUND"
    MODEL_PROVIDER_NOT_FOUND = "MODEL_PROVIDER_NOT_FOUND"
    MODEL_INITIALIZATION_ERROR = "MODEL_INITIALIZATION_ERROR"

    # API key errors (2xxx)
    API_KEY_MISSING = "API_KEY_MISSING"
    API_KEY_INVALID = "API_KEY_INVALID"
    API_KEY_EXPIRED = "API_KEY_EXPIRED"
    API_KEY_RATE_LIMITED = "API_KEY_RATE_LIMITED"

    # LLM errors (3xxx)
    LLM_ERROR = "LLM_ERROR"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    LLM_RATE_LIMITED = "LLM_RATE_LIMITED"
    LLM_CONTEXT_LENGTH_EXCEEDED = "LLM_CONTEXT_LENGTH_EXCEEDED"
    LLM_CONTENT_FILTER = "LLM_CONTENT_FILTER"
    LLM_INVALID_REQUEST = "LLM_INVALID_REQUEST"

    # Infrastructure errors (4xxx)
    REDIS_UNAVAILABLE = "REDIS_UNAVAILABLE"
    REDIS_CONNECTION_ERROR = "REDIS_CONNECTION_ERROR"
    REDIS_TIMEOUT = "REDIS_TIMEOUT"
    TEMPORAL_UNAVAILABLE = "TEMPORAL_UNAVAILABLE"
    TEMPORAL_CONNECTION_ERROR = "TEMPORAL_CONNECTION_ERROR"
    TEMPORAL_WORKFLOW_ERROR = "TEMPORAL_WORKFLOW_ERROR"
    DATABASE_ERROR = "DATABASE_ERROR"
    DATABASE_CONNECTION_ERROR = "DATABASE_CONNECTION_ERROR"

    # Agent errors (5xxx)
    AGENT_NOT_FOUND = "AGENT_NOT_FOUND"
    AGENT_INITIALIZATION_ERROR = "AGENT_INITIALIZATION_ERROR"
    AGENT_EXECUTION_ERROR = "AGENT_EXECUTION_ERROR"
    ORCHESTRATOR_NOT_FOUND = "ORCHESTRATOR_NOT_FOUND"

    # Validation errors (6xxx)
    VALIDATION_ERROR = "VALIDATION_ERROR"
    PAYLOAD_INVALID = "PAYLOAD_INVALID"
    PAYLOAD_SCHEMA_MISMATCH = "PAYLOAD_SCHEMA_MISMATCH"
    REQUIRED_FIELD_MISSING = "REQUIRED_FIELD_MISSING"

    # Configuration errors (7xxx)
    CONFIG_ERROR = "CONFIG_ERROR"
    CONFIG_MISSING = "CONFIG_MISSING"
    CONFIG_INVALID = "CONFIG_INVALID"

    # MCP errors (8xxx)
    MCP_CONNECTION_ERROR = "MCP_CONNECTION_ERROR"
    MCP_TOOL_ERROR = "MCP_TOOL_ERROR"
    MCP_SERVER_UNAVAILABLE = "MCP_SERVER_UNAVAILABLE"

    # Streaming errors (9xxx)
    STREAMING_ERROR = "STREAMING_ERROR"
    STREAMING_TIMEOUT = "STREAMING_TIMEOUT"
    STREAMING_INTERRUPTED = "STREAMING_INTERRUPTED"

    # Generic
    UNKNOWN_ERROR = "UNKNOWN_ERROR"


# =============================================================================
# Base Exception
# =============================================================================

class SynapseError(Exception):
    """
    Base exception for all Synapse errors.

    Attributes:
        message: Human-readable error message
        code: Machine-readable error code
        details: Additional error context
        http_status: Suggested HTTP status code for API responses
    """

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.UNKNOWN_ERROR,
        details: Optional[Dict[str, Any]] = None,
        http_status: int = 500,
    ):
        self.message = message
        self.code = code
        self.details = details or {}
        self.http_status = http_status
        super().__init__(message)

    def to_dict(self) -> Dict[str, Any]:
        """Convert exception to dictionary for API responses."""
        return {
            "error": True,
            "code": self.code.value,
            "message": self.message,
            "details": self.details,
        }

    def to_stream_event(self) -> str:
        """Convert exception to streaming event format."""
        import json
        from synapse.streaming.schemas import STREAM_TOKEN
        return f"{STREAM_TOKEN}: {json.dumps({'type': 'error', 'name': self.code.value, 'content': self.message, 'details': self.details})}"


# =============================================================================
# Model Errors
# =============================================================================

class ModelError(SynapseError):
    """Base class for model-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.MODEL_NOT_FOUND,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if model_name:
            details["model_name"] = model_name
        if provider:
            details["provider"] = provider
        super().__init__(message, code, details, http_status=400, **kwargs)


class ModelNotFoundError(ModelError):
    """Model name is not recognized or supported."""

    def __init__(self, model_name: str, provider: Optional[str] = None):
        message = f"Model '{model_name}' not found"
        if provider:
            message += f" for provider '{provider}'"
        message += ". Please check the model name or specify model_provider explicitly."
        super().__init__(
            message,
            code=ErrorCode.MODEL_NOT_FOUND,
            model_name=model_name,
            provider=provider,
        )


class ModelProviderNotFoundError(ModelError):
    """Model provider is not recognized or supported."""

    def __init__(self, provider: str, supported_providers: Optional[list] = None):
        supported = supported_providers or ["openai", "anthropic", "anthropic-vertex"]
        message = f"Model provider '{provider}' not found. Supported providers: {', '.join(supported)}"
        super().__init__(
            message,
            code=ErrorCode.MODEL_PROVIDER_NOT_FOUND,
            provider=provider,
            details={"supported_providers": supported},
        )


class ModelInitializationError(ModelError):
    """Failed to initialize the model."""

    def __init__(self, model_name: str, reason: str, provider: Optional[str] = None):
        message = f"Failed to initialize model '{model_name}': {reason}"
        super().__init__(
            message,
            code=ErrorCode.MODEL_INITIALIZATION_ERROR,
            model_name=model_name,
            provider=provider,
            details={"reason": reason},
        )


# =============================================================================
# API Key Errors
# =============================================================================

class APIKeyError(SynapseError):
    """Base class for API key errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.API_KEY_INVALID,
        provider: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if provider:
            details["provider"] = provider
        super().__init__(message, code, details, http_status=401, **kwargs)


class APIKeyMissingError(APIKeyError):
    """Required API key is not configured."""

    def __init__(self, provider: str, key_name: Optional[str] = None):
        key = key_name or f"{provider.upper()}_API_KEY"
        message = f"API key for '{provider}' is missing. Please set '{key}' in config or environment."
        super().__init__(message, code=ErrorCode.API_KEY_MISSING, provider=provider)


class APIKeyInvalidError(APIKeyError):
    """API key is invalid or malformed."""

    def __init__(self, provider: str, reason: Optional[str] = None):
        message = f"Invalid API key for '{provider}'"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.API_KEY_INVALID, provider=provider)


class APIKeyRateLimitedError(APIKeyError):
    """API key has hit rate limits."""

    def __init__(self, provider: str, retry_after: Optional[int] = None):
        message = f"Rate limit exceeded for '{provider}'"
        if retry_after:
            message += f". Retry after {retry_after} seconds."
        details = {"retry_after": retry_after} if retry_after else {}
        super().__init__(
            message,
            code=ErrorCode.API_KEY_RATE_LIMITED,
            provider=provider,
            details=details,
            http_status=429,
        )


# =============================================================================
# LLM Errors
# =============================================================================

class LLMError(SynapseError):
    """Base class for LLM-related errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.LLM_ERROR,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if model_name:
            details["model_name"] = model_name
        if provider:
            details["provider"] = provider
        super().__init__(message, code, details, http_status=502, **kwargs)


class LLMTimeoutError(LLMError):
    """LLM request timed out."""

    def __init__(self, model_name: str, timeout_seconds: Optional[int] = None):
        message = f"Request to model '{model_name}' timed out"
        if timeout_seconds:
            message += f" after {timeout_seconds} seconds"
        super().__init__(
            message,
            code=ErrorCode.LLM_TIMEOUT,
            model_name=model_name,
            details={"timeout_seconds": timeout_seconds} if timeout_seconds else {},
            http_status=504,
        )


class LLMRateLimitedError(LLMError):
    """LLM provider rate limit exceeded."""

    def __init__(self, provider: str, retry_after: Optional[int] = None):
        message = f"Rate limit exceeded for LLM provider '{provider}'"
        if retry_after:
            message += f". Retry after {retry_after} seconds."
        super().__init__(
            message,
            code=ErrorCode.LLM_RATE_LIMITED,
            provider=provider,
            details={"retry_after": retry_after} if retry_after else {},
            http_status=429,
        )


class ContextLengthExceededError(LLMError):
    """Input exceeds the model's context window."""

    def __init__(
        self,
        model_name: str,
        token_count: Optional[int] = None,
        max_tokens: Optional[int] = None,
    ):
        message = f"Context length exceeded for model '{model_name}'"
        if token_count and max_tokens:
            message += f". Input has {token_count} tokens, max is {max_tokens}."
        super().__init__(
            message,
            code=ErrorCode.LLM_CONTEXT_LENGTH_EXCEEDED,
            model_name=model_name,
            details={"token_count": token_count, "max_tokens": max_tokens},
            http_status=400,
        )


class ContentFilterError(LLMError):
    """Content was blocked by safety filters."""

    def __init__(self, model_name: str, reason: Optional[str] = None):
        message = f"Content blocked by safety filter for model '{model_name}'"
        if reason:
            message += f": {reason}"
        super().__init__(
            message,
            code=ErrorCode.LLM_CONTENT_FILTER,
            model_name=model_name,
            http_status=400,
        )


class LLMInvalidRequestError(LLMError):
    """Invalid request to LLM."""

    def __init__(self, message: str, model_name: Optional[str] = None):
        super().__init__(
            message,
            code=ErrorCode.LLM_INVALID_REQUEST,
            model_name=model_name,
            http_status=400,
        )


# =============================================================================
# Infrastructure Errors
# =============================================================================

class InfrastructureError(SynapseError):
    """Base class for infrastructure errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode,
        service: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if service:
            details["service"] = service
        super().__init__(message, code, details, http_status=503, **kwargs)


# Redis Errors
class RedisError(InfrastructureError):
    """Base class for Redis errors."""

    def __init__(self, message: str, code: ErrorCode = ErrorCode.REDIS_UNAVAILABLE, **kwargs):
        super().__init__(message, code, service="redis", **kwargs)


class RedisUnavailableError(RedisError):
    """Redis server is unavailable."""

    def __init__(self, url: Optional[str] = None, reason: Optional[str] = None):
        message = "Redis server is unavailable"
        if url:
            # Mask password in URL
            safe_url = _mask_url_password(url)
            message += f" at {safe_url}"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.REDIS_UNAVAILABLE, details={"url": url})


class RedisConnectionError(RedisError):
    """Failed to connect to Redis."""

    def __init__(self, url: Optional[str] = None, reason: Optional[str] = None):
        message = "Failed to connect to Redis"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.REDIS_CONNECTION_ERROR)


class RedisURLMissingError(RedisError):
    """Redis URL is required but not configured."""

    def __init__(self):
        message = "Redis URL is required for background streaming. Set 'redis_url' in config or REDIS_URL environment variable."
        super().__init__(message, code=ErrorCode.REDIS_UNAVAILABLE, http_status=500)


# Temporal Errors
class TemporalError(InfrastructureError):
    """Base class for Temporal errors."""

    def __init__(self, message: str, code: ErrorCode = ErrorCode.TEMPORAL_UNAVAILABLE, **kwargs):
        super().__init__(message, code, service="temporal", **kwargs)


class TemporalUnavailableError(TemporalError):
    """Temporal server is unavailable."""

    def __init__(self, host: Optional[str] = None, reason: Optional[str] = None):
        message = "Temporal server is unavailable"
        if host:
            message += f" at {host}"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.TEMPORAL_UNAVAILABLE)


class TemporalConnectionError(TemporalError):
    """Failed to connect to Temporal."""

    def __init__(self, host: Optional[str] = None, reason: Optional[str] = None):
        message = "Failed to connect to Temporal"
        if host:
            message += f" at {host}"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.TEMPORAL_CONNECTION_ERROR)


class TemporalHostMissingError(TemporalError):
    """Temporal host is required but not configured."""

    def __init__(self):
        message = "Temporal host is required for background streaming. Set 'temporal_host' in config or TEMPORAL_HOST environment variable."
        super().__init__(message, code=ErrorCode.TEMPORAL_UNAVAILABLE, http_status=500)


class TemporalWorkflowError(TemporalError):
    """Temporal workflow execution failed."""

    def __init__(self, workflow_id: str, reason: str):
        message = f"Workflow '{workflow_id}' failed: {reason}"
        super().__init__(
            message,
            code=ErrorCode.TEMPORAL_WORKFLOW_ERROR,
            details={"workflow_id": workflow_id, "reason": reason},
        )


# Database Errors
class DatabaseError(InfrastructureError):
    """Base class for database errors."""

    def __init__(self, message: str, code: ErrorCode = ErrorCode.DATABASE_ERROR, **kwargs):
        super().__init__(message, code, service="database", **kwargs)


class DatabaseConnectionError(DatabaseError):
    """Failed to connect to database."""

    def __init__(self, reason: Optional[str] = None):
        message = "Failed to connect to database"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.DATABASE_CONNECTION_ERROR)


class DatabaseURLMissingError(DatabaseError):
    """Database URL is required but not configured."""

    def __init__(self):
        message = "Database URL is required. Set 'database_url' in config or DATABASE_URL environment variable."
        super().__init__(message, code=ErrorCode.DATABASE_ERROR, http_status=500)


# =============================================================================
# Agent Errors
# =============================================================================

class AgentError(SynapseError):
    """Base class for agent errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.AGENT_NOT_FOUND,
        agent_name: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if agent_name:
            details["agent_name"] = agent_name
        super().__init__(message, code, details, http_status=400, **kwargs)


class AgentNotFoundError(AgentError):
    """Specified agent was not found."""

    def __init__(self, agent_name: str, available_agents: Optional[list] = None):
        message = f"Agent '{agent_name}' not found"
        if available_agents:
            message += f". Available agents: {', '.join(available_agents)}"
        super().__init__(
            message,
            code=ErrorCode.AGENT_NOT_FOUND,
            agent_name=agent_name,
            details={"available_agents": available_agents or []},
        )


class OrchestratorNotFoundError(AgentError):
    """Specified orchestrator was not found."""

    def __init__(self, orchestrator_name: str, available: Optional[list] = None):
        message = f"Orchestrator '{orchestrator_name}' not found"
        if available:
            message += f". Available orchestrators: {', '.join(available)}"
        super().__init__(
            message,
            code=ErrorCode.ORCHESTRATOR_NOT_FOUND,
            agent_name=orchestrator_name,
            details={"available_orchestrators": available or []},
        )


class AgentInitializationError(AgentError):
    """Failed to initialize agent."""

    def __init__(self, agent_name: str, reason: str):
        message = f"Failed to initialize agent '{agent_name}': {reason}"
        super().__init__(
            message,
            code=ErrorCode.AGENT_INITIALIZATION_ERROR,
            agent_name=agent_name,
            details={"reason": reason},
            http_status=500,
        )


class AgentExecutionError(AgentError):
    """Agent execution failed."""

    def __init__(self, agent_name: str, reason: str):
        message = f"Agent '{agent_name}' execution failed: {reason}"
        super().__init__(
            message,
            code=ErrorCode.AGENT_EXECUTION_ERROR,
            agent_name=agent_name,
            details={"reason": reason},
            http_status=500,
        )


# =============================================================================
# Validation Errors
# =============================================================================

class ValidationError(SynapseError):
    """Base class for validation errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.VALIDATION_ERROR,
        field: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if field:
            details["field"] = field
        super().__init__(message, code, details, http_status=422, **kwargs)


class PayloadInvalidError(ValidationError):
    """Request payload is invalid."""

    def __init__(self, reason: str, field: Optional[str] = None):
        message = f"Invalid request payload: {reason}"
        super().__init__(message, code=ErrorCode.PAYLOAD_INVALID, field=field)


class PayloadSchemaMismatchError(ValidationError):
    """Request payload doesn't match expected schema."""

    def __init__(self, errors: list, schema_name: Optional[str] = None):
        message = "Request payload doesn't match expected schema"
        if schema_name:
            message += f" ({schema_name})"
        super().__init__(
            message,
            code=ErrorCode.PAYLOAD_SCHEMA_MISMATCH,
            details={"validation_errors": errors, "schema": schema_name},
        )


class RequiredFieldMissingError(ValidationError):
    """Required field is missing from request."""

    def __init__(self, field: str, message: Optional[str] = None):
        msg = message or f"Required field '{field}' is missing"
        super().__init__(msg, code=ErrorCode.REQUIRED_FIELD_MISSING, field=field)


# =============================================================================
# Configuration Errors
# =============================================================================

class ConfigError(SynapseError):
    """Base class for configuration errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.CONFIG_ERROR,
        config_key: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if config_key:
            details["config_key"] = config_key
        super().__init__(message, code, details, http_status=500, **kwargs)


class ConfigMissingError(ConfigError):
    """Required configuration is missing."""

    def __init__(self, key: str, env_var: Optional[str] = None):
        message = f"Required configuration '{key}' is missing"
        if env_var:
            message += f". Set via config or {env_var} environment variable."
        super().__init__(message, code=ErrorCode.CONFIG_MISSING, config_key=key)


class ConfigInvalidError(ConfigError):
    """Configuration value is invalid."""

    def __init__(self, key: str, reason: str):
        message = f"Invalid configuration for '{key}': {reason}"
        super().__init__(message, code=ErrorCode.CONFIG_INVALID, config_key=key)


# =============================================================================
# MCP Errors
# =============================================================================

class MCPError(SynapseError):
    """Base class for MCP errors."""

    def __init__(
        self,
        message: str,
        code: ErrorCode = ErrorCode.MCP_CONNECTION_ERROR,
        server_name: Optional[str] = None,
        **kwargs,
    ):
        details = kwargs.pop("details", {})
        if server_name:
            details["server_name"] = server_name
        super().__init__(message, code, details, http_status=502, **kwargs)


class MCPConnectionError(MCPError):
    """Failed to connect to MCP server."""

    def __init__(self, server_name: str, reason: Optional[str] = None):
        message = f"Failed to connect to MCP server '{server_name}'"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.MCP_CONNECTION_ERROR, server_name=server_name)


class MCPServerUnavailableError(MCPError):
    """MCP server is unavailable."""

    def __init__(self, server_name: str, url: Optional[str] = None):
        message = f"MCP server '{server_name}' is unavailable"
        if url:
            message += f" at {url}"
        super().__init__(
            message,
            code=ErrorCode.MCP_SERVER_UNAVAILABLE,
            server_name=server_name,
            details={"url": url} if url else {},
        )


class MCPToolError(MCPError):
    """Error executing MCP tool."""

    def __init__(self, tool_name: str, server_name: str, reason: str):
        message = f"MCP tool '{tool_name}' from server '{server_name}' failed: {reason}"
        super().__init__(
            message,
            code=ErrorCode.MCP_TOOL_ERROR,
            server_name=server_name,
            details={"tool_name": tool_name, "reason": reason},
        )


# =============================================================================
# Streaming Errors (keeping backward compatibility)
# =============================================================================

class StreamingError(SynapseError):
    """Base exception for streaming errors."""

    def __init__(self, message: str, code: ErrorCode = ErrorCode.STREAMING_ERROR, **kwargs):
        super().__init__(message, code, http_status=500, **kwargs)


class StreamingTimeoutError(StreamingError):
    """Timeout waiting for streaming data."""

    def __init__(self, timeout_seconds: Optional[int] = None):
        message = "Streaming timed out"
        if timeout_seconds:
            message += f" after {timeout_seconds} seconds"
        super().__init__(
            message,
            code=ErrorCode.STREAMING_TIMEOUT,
            details={"timeout_seconds": timeout_seconds} if timeout_seconds else {},
            http_status=504,
        )


class StreamingInterruptedError(StreamingError):
    """Streaming was interrupted."""

    def __init__(self, reason: Optional[str] = None):
        message = "Streaming was interrupted"
        if reason:
            message += f": {reason}"
        super().__init__(message, code=ErrorCode.STREAMING_INTERRUPTED)


# =============================================================================
# Error Handler Registry
# =============================================================================

# Global registry for custom error handlers
_error_handlers: Dict[Type[Exception], Callable[[Exception], Dict[str, Any]]] = {}


def register_error_handler(
    exception_type: Type[Exception],
) -> Callable[[Callable], Callable]:
    """
    Decorator to register a custom error handler.

    Usage:
        @register_error_handler(MyCustomError)
        def handle_my_error(error: MyCustomError) -> dict:
            return {
                "code": "MY_ERROR",
                "message": str(error),
                "details": {"custom": "data"},
            }
    """
    def decorator(handler: Callable[[Exception], Dict[str, Any]]) -> Callable:
        _error_handlers[exception_type] = handler
        return handler
    return decorator


def get_error_handler(exception_type: Type[Exception]) -> Optional[Callable]:
    """Get registered handler for an exception type."""
    # Check exact match first
    if exception_type in _error_handlers:
        return _error_handlers[exception_type]
    # Check parent classes
    for exc_type, handler in _error_handlers.items():
        if issubclass(exception_type, exc_type):
            return handler
    return None


def handle_error(error: Exception) -> Dict[str, Any]:
    """
    Handle an exception using registered handlers or default handling.

    Returns a dictionary suitable for API responses.
    """
    # Check for custom handler
    handler = get_error_handler(type(error))
    if handler:
        return handler(error)

    # Default handling for SynapseError
    if isinstance(error, SynapseError):
        return error.to_dict()

    # Generic fallback
    return {
        "error": True,
        "code": ErrorCode.UNKNOWN_ERROR.value,
        "message": str(error),
        "details": {"type": type(error).__name__},
    }


class ErrorHandler:
    """
    Context manager and utility for error handling.

    Usage:
        with ErrorHandler() as handler:
            result = await risky_operation()
        if handler.error:
            return handler.response()

        # Or as decorator
        @ErrorHandler.wrap
        async def my_function():
            ...
    """

    def __init__(self):
        self.error: Optional[Exception] = None
        self._result: Optional[Dict[str, Any]] = None

    def __enter__(self) -> "ErrorHandler":
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> bool:
        if exc_val:
            self.error = exc_val
            self._result = handle_error(exc_val)
            return True  # Suppress the exception
        return False

    def response(self) -> Dict[str, Any]:
        """Get the error response dictionary."""
        return self._result or {"error": False}

    def stream_event(self) -> str:
        """Get the error as a streaming event."""
        if self.error and isinstance(self.error, SynapseError):
            return self.error.to_stream_event()
        if self._result:
            import json
            from synapse.streaming.schemas import STREAM_TOKEN
            return f"{STREAM_TOKEN}: {json.dumps({'type': 'error', 'name': self._result.get('code', 'UNKNOWN_ERROR'), 'content': self._result.get('message', 'Unknown error'), 'details': self._result.get('details', {})})}"
        return ""

    @staticmethod
    def wrap(func: Callable) -> Callable:
        """Decorator to wrap function with error handling."""
        import asyncio
        import functools

        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                return handle_error(e)

        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                return handle_error(e)

        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper


# =============================================================================
# Utility Functions
# =============================================================================

def _mask_url_password(url: str) -> str:
    """Mask password in URL for safe logging."""
    from urllib.parse import urlparse, urlunparse
    try:
        parsed = urlparse(url)
        if parsed.password:
            netloc = f"{parsed.username}:****@{parsed.hostname}"
            if parsed.port:
                netloc += f":{parsed.port}"
            return urlunparse(parsed._replace(netloc=netloc))
        return url
    except Exception:
        return url


def wrap_llm_error(error: Exception, model_name: str, provider: str) -> SynapseError:
    """
    Wrap LLM provider errors into Synapse errors.

    This function detects common error patterns from OpenAI, Anthropic, Vertex AI, etc.
    and converts them to appropriate SynapseError subclasses.

    Handles these SDK exception types:
    - OpenAI: NotFoundError, RateLimitError, AuthenticationError, APITimeoutError, etc.
    - Anthropic: NotFoundError, RateLimitError, AuthenticationError, APITimeoutError, etc.
    - Vertex AI: NotFound, ResourceExhausted, PermissionDenied, etc.
    """
    error_str = str(error).lower()
    error_type = type(error).__name__

    # ==========================================================================
    # Check by exception TYPE NAME first (most reliable)
    # Both OpenAI and Anthropic SDKs use these class names
    # ==========================================================================

    # NotFoundError - Model not found
    if "notfound" in error_type.lower():
        return ModelNotFoundError(model_name, provider)

    # RateLimitError - Rate limited
    if "ratelimit" in error_type.lower():
        return LLMRateLimitedError(provider)

    # AuthenticationError - Invalid API key
    if "authentication" in error_type.lower():
        return APIKeyInvalidError(provider, str(error))

    # PermissionDenied - Permission issues
    if "permissiondenied" in error_type.lower():
        return APIKeyInvalidError(provider, str(error))

    # APITimeoutError - Timeout
    if "timeout" in error_type.lower():
        return LLMTimeoutError(model_name)

    # BadRequestError - Invalid request
    if "badrequest" in error_type.lower():
        return LLMInvalidRequestError(str(error), model_name)

    # ContentFilterFinishReasonError (OpenAI specific)
    if "contentfilter" in error_type.lower():
        return ContentFilterError(model_name, str(error))

    # LengthFinishReasonError (OpenAI specific) - context length
    if "lengthfinish" in error_type.lower():
        return ContextLengthExceededError(model_name)

    # ==========================================================================
    # Check by error MESSAGE (fallback for wrapped errors)
    # ==========================================================================

    # Rate limiting
    if "rate" in error_str and "limit" in error_str:
        return LLMRateLimitedError(provider)
    if "429" in str(error) or "too many requests" in error_str:
        return LLMRateLimitedError(provider)
    if "resource exhausted" in error_str or "resourceexhausted" in error_str:
        return LLMRateLimitedError(provider)

    # Context length
    if "context" in error_str and ("length" in error_str or "token" in error_str):
        return ContextLengthExceededError(model_name)
    if "maximum context length" in error_str:
        return ContextLengthExceededError(model_name)
    if "token limit" in error_str or "max_tokens" in error_str:
        return ContextLengthExceededError(model_name)

    # Authentication / Authorization
    if "api key" in error_str or "api_key" in error_str:
        return APIKeyInvalidError(provider, str(error))
    if "authentication" in error_str or "unauthorized" in error_str:
        return APIKeyInvalidError(provider, str(error))
    if "invalid x-api-key" in error_str:
        return APIKeyInvalidError(provider, str(error))
    if "401" in str(error) or "403" in str(error):
        return APIKeyInvalidError(provider, str(error))
    if "permission" in error_str and "denied" in error_str:
        return APIKeyInvalidError(provider, str(error))

    # Content filter / Safety
    if "content" in error_str and ("filter" in error_str or "policy" in error_str or "safety" in error_str):
        return ContentFilterError(model_name, str(error))
    if "blocked" in error_str and ("safety" in error_str or "content" in error_str):
        return ContentFilterError(model_name, str(error))

    # Timeout
    if "timeout" in error_str or "timed out" in error_str:
        return LLMTimeoutError(model_name)
    if "deadline exceeded" in error_str:
        return LLMTimeoutError(model_name)

    # Model not found - check multiple patterns
    # OpenAI: "The model `xxx` does not exist"
    # Vertex AI: "Publisher Model ... was not found"
    # Anthropic: "model not found"
    if "not found" in error_str or "not_found" in error_str:
        return ModelNotFoundError(model_name, provider)
    if "does not exist" in error_str:
        return ModelNotFoundError(model_name, provider)
    if "404" in str(error) and ("model" in error_str or "publisher" in error_str):
        return ModelNotFoundError(model_name, provider)
    if "invalid model" in error_str or "unknown model" in error_str:
        return ModelNotFoundError(model_name, provider)

    # Invalid request
    if "invalid" in error_str and "request" in error_str:
        return LLMInvalidRequestError(str(error), model_name)
    if "400" in str(error):
        return LLMInvalidRequestError(str(error), model_name)

    # Connection errors
    if "connection" in error_str and ("error" in error_str or "refused" in error_str):
        return LLMError(
            f"Failed to connect to {provider}: {error}",
            code=ErrorCode.LLM_ERROR,
            model_name=model_name,
            provider=provider,
        )

    # Generic LLM error
    return LLMError(str(error), model_name=model_name, provider=provider)


# =============================================================================
# Exports
# =============================================================================

__all__ = [
    # Base
    "SynapseError",
    "ErrorCode",
    # Model
    "ModelError",
    "ModelNotFoundError",
    "ModelProviderNotFoundError",
    "ModelInitializationError",
    # API Key
    "APIKeyError",
    "APIKeyMissingError",
    "APIKeyInvalidError",
    "APIKeyRateLimitedError",
    # LLM
    "LLMError",
    "LLMTimeoutError",
    "LLMRateLimitedError",
    "ContextLengthExceededError",
    "ContentFilterError",
    "LLMInvalidRequestError",
    # Infrastructure
    "InfrastructureError",
    "RedisError",
    "RedisUnavailableError",
    "RedisConnectionError",
    "RedisURLMissingError",
    "TemporalError",
    "TemporalUnavailableError",
    "TemporalConnectionError",
    "TemporalHostMissingError",
    "TemporalWorkflowError",
    "DatabaseError",
    "DatabaseConnectionError",
    "DatabaseURLMissingError",
    # Agent
    "AgentError",
    "AgentNotFoundError",
    "OrchestratorNotFoundError",
    "AgentInitializationError",
    "AgentExecutionError",
    # Validation
    "ValidationError",
    "PayloadInvalidError",
    "PayloadSchemaMismatchError",
    "RequiredFieldMissingError",
    # Config
    "ConfigError",
    "ConfigMissingError",
    "ConfigInvalidError",
    # MCP
    "MCPError",
    "MCPConnectionError",
    "MCPServerUnavailableError",
    "MCPToolError",
    # Streaming
    "StreamingError",
    "StreamingTimeoutError",
    "StreamingInterruptedError",
    # Utilities
    "ErrorHandler",
    "register_error_handler",
    "get_error_handler",
    "handle_error",
    "wrap_llm_error",
]
