"""
Synapse Core Module

Provides configuration, logging, database handling, and base DAO classes.
"""

from synapse.core.config import SynapseConfig, create_config
from synapse.core.logging import (
    get_logger,
    configure_logging,
    generate_request_id,
    set_request_id,
    get_request_id,
)
from synapse.core.database import ConnectionHandler
from synapse.core.base_dao import BaseDAO
from synapse.core.factory import SynapseFactory, Synapse
from synapse.core.exceptions import (
    # Base
    SynapseError,
    ErrorCode,
    # Model
    ModelError,
    ModelNotFoundError,
    ModelProviderNotFoundError,
    ModelInitializationError,
    # API Key
    APIKeyError,
    APIKeyMissingError,
    APIKeyInvalidError,
    APIKeyRateLimitedError,
    # LLM
    LLMError,
    LLMTimeoutError,
    LLMRateLimitedError,
    ContextLengthExceededError,
    ContentFilterError,
    LLMInvalidRequestError,
    # Infrastructure
    InfrastructureError,
    RedisError,
    RedisUnavailableError,
    RedisConnectionError,
    RedisURLMissingError,
    TemporalError,
    TemporalUnavailableError,
    TemporalConnectionError,
    TemporalHostMissingError,
    TemporalWorkflowError,
    DatabaseError,
    DatabaseConnectionError,
    DatabaseURLMissingError,
    # Agent
    AgentError,
    AgentNotFoundError,
    OrchestratorNotFoundError,
    AgentInitializationError,
    AgentExecutionError,
    # Validation
    ValidationError,
    PayloadInvalidError,
    PayloadSchemaMismatchError,
    RequiredFieldMissingError,
    # Config
    ConfigError,
    ConfigMissingError,
    ConfigInvalidError,
    # MCP
    MCPError,
    MCPConnectionError,
    MCPServerUnavailableError,
    MCPToolError,
    # Streaming
    StreamingError,
    StreamingTimeoutError,
    StreamingInterruptedError,
    # Utilities
    ErrorHandler,
    register_error_handler,
    get_error_handler,
    handle_error,
    wrap_llm_error,
)

__all__ = [
    # Config
    "SynapseConfig",
    "create_config",
    # Logging
    "get_logger",
    "configure_logging",
    "generate_request_id",
    "set_request_id",
    "get_request_id",
    # Database
    "ConnectionHandler",
    "BaseDAO",
    # Factory
    "SynapseFactory",
    "Synapse",
    # Exceptions - Base
    "SynapseError",
    "ErrorCode",
    # Exceptions - Model
    "ModelError",
    "ModelNotFoundError",
    "ModelProviderNotFoundError",
    "ModelInitializationError",
    # Exceptions - API Key
    "APIKeyError",
    "APIKeyMissingError",
    "APIKeyInvalidError",
    "APIKeyRateLimitedError",
    # Exceptions - LLM
    "LLMError",
    "LLMTimeoutError",
    "LLMRateLimitedError",
    "ContextLengthExceededError",
    "ContentFilterError",
    "LLMInvalidRequestError",
    # Exceptions - Infrastructure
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
    # Exceptions - Agent
    "AgentError",
    "AgentNotFoundError",
    "OrchestratorNotFoundError",
    "AgentInitializationError",
    "AgentExecutionError",
    # Exceptions - Validation
    "ValidationError",
    "PayloadInvalidError",
    "PayloadSchemaMismatchError",
    "RequiredFieldMissingError",
    # Exceptions - Config
    "ConfigError",
    "ConfigMissingError",
    "ConfigInvalidError",
    # Exceptions - MCP
    "MCPError",
    "MCPConnectionError",
    "MCPServerUnavailableError",
    "MCPToolError",
    # Exceptions - Streaming
    "StreamingError",
    "StreamingTimeoutError",
    "StreamingInterruptedError",
    # Error Utilities
    "ErrorHandler",
    "register_error_handler",
    "get_error_handler",
    "handle_error",
    "wrap_llm_error",
]
