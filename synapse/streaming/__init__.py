"""
Streaming module for Synapse.

Provides streaming chat capabilities with DirectStreamingService - simple in-process
agent execution that handles all streaming, message persistence, and conversation history.

Usage:
    # Simple streaming (recommended)
    from synapse import Synapse, QuestionSchema

    async with Synapse.from_env() as synapse:
        question = QuestionSchema(
            message="Hello!",
            product="my-app",
            agent_name="web_search_agent",  # or agent_type="conversational"
        )
        async for event in synapse.stream_chat(question, {"user_id": "123"}):
            print(event)

    # Or use DirectStreamingService directly
    from synapse.streaming import DirectStreamingService

    service = DirectStreamingService(thread_service, agent_config)
    async for event in service.stream_chat(question, user_data):
        yield event

Note:
    StreamingService (Temporal/Redis-based) is deprecated and kept for reference only.
    Use DirectStreamingService for all streaming needs.
"""

from synapse.streaming.schemas import (
    QuestionSchema,
    StreamEvent,
    StreamEventType,
    StreamingTaskInput,
    StreamingTaskResult,
    StreamChunk,
    STREAM_TOKEN,
)
from synapse.streaming.exceptions import (
    StreamingError,
    StreamingConnectionError,
    StreamingTimeoutError,
    WorkflowExecutionError,
    RedisStreamError,
    AgentExecutionError,
)
from synapse.streaming.redis_client import (
    RedisClient,
    RedisClientProtocol,
)
from synapse.streaming.services import (
    StreamingService,
    StreamingServiceProtocol,
)
from synapse.streaming.direct_streaming import DirectStreamingService
from synapse.streaming.background_streaming import BackgroundStreamingService
from synapse.streaming.agent_runner import (
    AgentRunner,
    AgentRegistry,
    AgentProtocol,
)
from synapse.streaming.threads_helper import ThreadsHelper
from synapse.streaming.utils import (
    format_stream_event,
    format_thread_created,
    format_user_message_created,
    format_stream_start,
    format_stream_chunk,
    format_stream_end,
    format_tool_start,
    format_tool_used,
    format_assistant_message_created,
    format_error,
    format_with_token,
    MessageBuffer,
    AssistantMessageBuffer,
    parse_redis_chunk,
)
from synapse.streaming.temporal import (
    TemporalClient,
    TemporalClientProtocol,
    StreamingWorkflowClient,
    StreamingTaskWorkflow,
    run_streaming_task,
    create_streaming_worker,
    StreamingWorkerRunner,
    run_worker,
)

__all__ = [
    # Schemas
    "QuestionSchema",
    "StreamEvent",
    "StreamEventType",
    "StreamingTaskInput",
    "StreamingTaskResult",
    "StreamChunk",
    "STREAM_TOKEN",
    # Exceptions
    "StreamingError",
    "StreamingConnectionError",
    "StreamingTimeoutError",
    "WorkflowExecutionError",
    "RedisStreamError",
    "AgentExecutionError",
    # Redis
    "RedisClient",
    "RedisClientProtocol",
    # Services
    "StreamingService",
    "StreamingServiceProtocol",
    "DirectStreamingService",
    "BackgroundStreamingService",
    "ThreadsHelper",
    # Agent Runner
    "AgentRunner",
    "AgentRegistry",
    "AgentProtocol",
    # Utils
    "format_stream_event",
    "format_thread_created",
    "format_user_message_created",
    "format_stream_start",
    "format_stream_chunk",
    "format_stream_end",
    "format_tool_start",
    "format_tool_used",
    "format_assistant_message_created",
    "format_error",
    "format_with_token",
    "MessageBuffer",
    "AssistantMessageBuffer",
    "parse_redis_chunk",
    # Temporal
    "TemporalClient",
    "TemporalClientProtocol",
    "StreamingWorkflowClient",
    "StreamingTaskWorkflow",
    "run_streaming_task",
    "create_streaming_worker",
    "StreamingWorkerRunner",
    "run_worker",
]
