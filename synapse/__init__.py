"""
Synapse - A Chat Service Library

Synapse combines thread/message management with AI agent capabilities.
Integrates with ai-genetic agents out of the box.

Features:
- Thread and message management with conversation tree support
- Agent execution with ai-genetic integration (web_search_agent, analytic_agent, etc.)
- Direct streaming (no Temporal/Redis required) or distributed streaming
- Async database operations with SQLAlchemy
- Plug-and-play architecture for external services

Quick Start (Simple Streaming):
    from synapse import Synapse, QuestionSchema

    async with Synapse({
        "database_url": "postgresql+asyncpg://...",
        "openai_api_key": "sk-...",
    }) as synapse:
        question = QuestionSchema(
            message="Search the web for Python tutorials",
            product="my-app",
            agent_name="web_search_agent",  # Uses ai-genetic agent
        )
        async for event in synapse.stream_chat(question, {"user_id": "123"}):
            print(event)  # SSE formatted events

    # Or use environment variables
    async with Synapse.from_env() as synapse:
        ...

Available Agents (from ai-genetic):
    - web_search_agent: Web search and scraping
    - analytic_agent: Data analysis
    - browser_agent: Browser automation
    - executor_agent: Code execution
    - file_generator_agent: Document generation
    - knowledge_base_agent: Knowledge base queries

Factory Pattern (Advanced):
    from synapse import SynapseFactory

    factory = SynapseFactory({
        "database_url": "postgresql+asyncpg://...",
        "openai_api_key": "sk-...",
    })

    async with factory.create_connection() as conn:
        thread_service = factory.create_thread_service(conn)
        streaming_service = factory.create_direct_streaming_service(thread_service)
"""

__version__ = "0.1.0"
__author__ = "Synapse Team"

from synapse.core import (
    SynapseConfig,
    create_config,
    ConnectionHandler,
    BaseDAO,
    get_logger,
    configure_logging,
    SynapseFactory,
    Synapse,
    # Exceptions
    SynapseError,
    ErrorCode,
    ModelNotFoundError,
    ModelProviderNotFoundError,
    APIKeyMissingError,
    APIKeyInvalidError,
    ContextLengthExceededError,
    LLMError,
    LLMTimeoutError,
    RedisUnavailableError,
    RedisConnectionError,
    TemporalUnavailableError,
    TemporalConnectionError,
    AgentNotFoundError,
    AgentExecutionError,
    ValidationError,
    PayloadInvalidError,
    ConfigMissingError,
    MCPError,
    StreamingError,
    ErrorHandler,
    register_error_handler,
    handle_error,
    wrap_llm_error,
)

from synapse.chat import (
    # Prefixed models (recommended)
    SynapseThread,
    SynapseThreadMessage,
    SynapseTask,
    SynapseAgentType,
    SynapseMessageRole,
    SynapseTaskStatus,
    # Aliases for backward compatibility
    Thread,
    ThreadMessage,
    Task,
    AgentType,
    MessageRole,
    TaskStatus,
    # Services
    ThreadService,
    ConversationTree,
    # Schemas
    CreateThreadRequest,
    CreateMessageRequest,
    ThreadSchema,
    ThreadMessageSchema,
    ThreadQueryParams,
    # Exceptions
    ThreadNotFoundError,
    ThreadCreationError,
    ThreadMessageCreationError,
)

from synapse.agents import (
    BaseAgent,
    AgentRegistry,
    register_agent,
    get_agent,
    ResponseHandler,
)

from synapse.tools import (
    BaseTool,
    tool,
    ToolRegistry,
    register_tool,
    get_tool,
)

from synapse.streaming import (
    QuestionSchema,
    StreamEvent,
    StreamEventType,
    StreamingService,
    StreamingServiceProtocol,
    DirectStreamingService,
    BackgroundStreamingService,
    AgentRunner,
    AgentRegistry as StreamingAgentRegistry,
    RedisClient,
    RedisClientProtocol,
    TemporalClient,
    TemporalClientProtocol,
    StreamingWorkflowClient,
    StreamingWorkerRunner,
    create_streaming_worker,
    ThreadsHelper,
    StreamingError,
)

__all__ = [
    # Version
    "__version__",
    # Core
    "Synapse",
    "SynapseFactory",
    "SynapseConfig",
    "create_config",
    "ConnectionHandler",
    "BaseDAO",
    "get_logger",
    "configure_logging",
    # Exceptions
    "SynapseError",
    "ErrorCode",
    "ModelNotFoundError",
    "ModelProviderNotFoundError",
    "APIKeyMissingError",
    "APIKeyInvalidError",
    "ContextLengthExceededError",
    "LLMError",
    "LLMTimeoutError",
    "RedisUnavailableError",
    "RedisConnectionError",
    "TemporalUnavailableError",
    "TemporalConnectionError",
    "AgentNotFoundError",
    "AgentExecutionError",
    "ValidationError",
    "PayloadInvalidError",
    "ConfigMissingError",
    "MCPError",
    "StreamingError",
    "ErrorHandler",
    "register_error_handler",
    "handle_error",
    "wrap_llm_error",
    # Chat Models (prefixed - recommended)
    "SynapseThread",
    "SynapseThreadMessage",
    "SynapseTask",
    "SynapseAgentType",
    "SynapseMessageRole",
    "SynapseTaskStatus",
    # Chat Models (aliases - backward compatibility)
    "Thread",
    "ThreadMessage",
    "Task",
    "AgentType",
    "MessageRole",
    "TaskStatus",
    # Chat Services
    "ThreadService",
    "ConversationTree",
    # Chat Schemas
    "CreateThreadRequest",
    "CreateMessageRequest",
    "ThreadSchema",
    "ThreadMessageSchema",
    "ThreadQueryParams",
    # Chat Exceptions
    "ThreadNotFoundError",
    "ThreadCreationError",
    "ThreadMessageCreationError",
    # Agents
    "BaseAgent",
    "AgentRegistry",
    "register_agent",
    "get_agent",
    "ResponseHandler",
    # Tools
    "BaseTool",
    "tool",
    "ToolRegistry",
    "register_tool",
    "get_tool",
    # Streaming
    "QuestionSchema",
    "StreamEvent",
    "StreamEventType",
    "StreamingService",
    "StreamingServiceProtocol",
    "DirectStreamingService",
    "BackgroundStreamingService",
    "AgentRunner",
    "StreamingAgentRegistry",
    "RedisClient",
    "RedisClientProtocol",
    "TemporalClient",
    "TemporalClientProtocol",
    "StreamingWorkflowClient",
    "StreamingWorkerRunner",
    "create_streaming_worker",
    "ThreadsHelper",
    "StreamingError",
]
