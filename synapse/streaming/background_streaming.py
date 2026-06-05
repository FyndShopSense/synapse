"""
Background Streaming Service for Synapse.

Provides Temporal + Redis based streaming that runs agents in background
workers and streams results via Redis streams.

Usage:
    from synapse.streaming import BackgroundStreamingService

    service = BackgroundStreamingService(
        thread_service=thread_service,
        config={
            "redis_url": "redis://localhost:6379",
            "temporal_host": "localhost:7233",
            "temporal_namespace": "default",
            "task_queue": "streaming-tasks",
            "openai_api_key": "sk-...",
            "database_url": "postgresql+asyncpg://...",
        },
    )

    async for event in service.stream_chat(question, user_data):
        yield event
"""

import asyncio
import json
import uuid
from typing import Any, AsyncIterator, Dict, Optional

import redis.asyncio as redis

from synapse.chat.services import ThreadService
from synapse.chat.schemas import CreateThreadRequest, CreateMessageRequest
from synapse.core.logging import get_logger
from synapse.core.exceptions import (
    RedisURLMissingError,
    RedisConnectionError,
    TemporalHostMissingError,
    TemporalConnectionError,
    DatabaseURLMissingError,
    ValidationError,
    StreamingError,
)
from synapse.streaming.schemas import QuestionSchema, StreamEvent, StreamEventType, STREAM_TOKEN
from synapse.streaming.temporal.client import StreamingWorkflowClient

logger = get_logger(__name__)


class BackgroundStreamingService:
    """
    Background streaming service using Temporal workflows and Redis streams.

    This service:
    1. Creates thread and user message
    2. Starts a Temporal workflow to run the agent in background
    3. Streams chunks from Redis as they're produced by the worker

    Benefits:
    - Agent runs in separate worker process (scalable)
    - Client can reconnect and resume from where it left off
    - Supports long-running agent tasks
    """

    DEFAULT_STREAM_TIMEOUT = 600  # 10 minutes
    DEFAULT_BLOCK_TIMEOUT = 15000  # 15 seconds

    def __init__(
        self,
        thread_service: ThreadService,
        config: Dict[str, Any],
    ):
        """
        Initialize background streaming service.

        Args:
            thread_service: ThreadService for message operations
            config: Configuration dictionary with:
                - redis_url: Redis connection URL
                - temporal_host: Temporal server host
                - temporal_namespace: Temporal namespace (default: "default")
                - task_queue: Temporal task queue (default: "streaming-tasks")
                - openai_api_key: OpenAI API key for agents
                - database_url: Database URL for message persistence
                - stream_timeout: Max stream read time in seconds (default: 600)
        """
        self.thread_service = thread_service
        self.config = config

        # Validate required config
        self.redis_url = config.get("redis_url")
        if not self.redis_url:
            raise RedisURLMissingError()

        self.temporal_host = config.get("temporal_host")
        if not self.temporal_host:
            raise TemporalHostMissingError()

        self.database_url = config.get("database_url")
        if not self.database_url:
            raise DatabaseURLMissingError()

        self.temporal_namespace = config.get("temporal_namespace", "default")
        self.task_queue = config.get("task_queue", "streaming-tasks")
        self.openai_api_key = config.get("openai_api_key")
        self.anthropic_api_key = config.get("anthropic_api_key")
        self.gcp_project_id = config.get("gcp_project_id")
        self.cloud_ml_region = config.get("cloud_ml_region")
        self.stream_timeout = config.get("stream_timeout", self.DEFAULT_STREAM_TIMEOUT)

        self._workflow_client: Optional[StreamingWorkflowClient] = None

    @property
    def workflow_client(self) -> StreamingWorkflowClient:
        """Get or create workflow client."""
        if self._workflow_client is None:
            self._workflow_client = StreamingWorkflowClient(
                temporal_host=self.temporal_host,
                temporal_namespace=self.temporal_namespace,
                task_queue=self.task_queue,
            )
        return self._workflow_client

    async def stream_chat(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> AsyncIterator[str]:
        """
        Stream chat response via Temporal workflow + Redis.

        This method:
        1. Creates thread if needed
        2. Creates user message
        3. Starts Temporal workflow
        4. Streams chunks from Redis

        Args:
            question: Question input schema
            user_data: User data dictionary with user_id, org_id, email

        Yields:
            SSE formatted events (data: {...}\n\n)
        """
        task_id = str(uuid.uuid4())
        redis_stream_key = f"stream:task:{task_id}"
        redis_client = None

        try:
            # 1. Create or get thread
            if question.thread_id:
                thread_id = question.thread_id
            else:
                create_thread_request = CreateThreadRequest(
                    product=question.product,
                    user_id=user_data.get("user_id"),
                    org_id=user_data.get("org_id"),
                    title=question.message[:50] if question.message else "New Chat",
                )
                thread = await self.thread_service.create_thread(create_thread_request)
                thread_id = str(thread.id)
                yield self._format_event("thread_created", thread_id)

            # 2. Create user message
            create_message_request = CreateMessageRequest(
                role="user",
                content=question.message,
                product=question.product,
                thread_uuid=uuid.UUID(thread_id),
            )
            user_message = await self.thread_service.create_thread_message(
                create_message_request=create_message_request,
                user_id=str(user_data.get("user_id")) if user_data.get("user_id") else None,
                org_id=str(user_data.get("org_id")) if user_data.get("org_id") else None,
            )
            user_message_id = str(user_message.id)
            yield self._format_event("user_message_created", user_message_id)

            # 3. Create task record in database (for active_task tracking)
            await self.thread_service.create_task(
                thread_id=uuid.UUID(thread_id),
                task_id=uuid.UUID(task_id),
            )

            # 4. Start Temporal workflow
            await self.workflow_client.start_streaming_workflow(
                task_id=task_id,
                query=question.message,
                user_data_dict=user_data,
                product=question.product,
                thread_id=thread_id,
                user_message_id=user_message_id,
                model=question.model or "gpt-4o-mini",
                model_provider=question.model_provider,
                direct_llm=question.direct_llm,
                mcp_configs=question.mcp_configs,
                agent_name=question.agent_name,
                agent_type=question.agent_type or "super",
                metadata=question.metadata,
                openai_api_key=self.openai_api_key,
                anthropic_api_key=self.anthropic_api_key,
                gcp_project_id=self.gcp_project_id,
                cloud_ml_region=self.cloud_ml_region,
                redis_url=self.redis_url,
                database_url=self.database_url,
            )

            logger.info(
                "background_workflow_started",
                task_id=task_id,
                thread_id=thread_id,
            )

            # 4. Stream chunks from Redis
            redis_client = redis.from_url(self.redis_url, decode_responses=False)

            async for chunk in self._stream_from_redis(
                redis_client, redis_stream_key, task_id
            ):
                yield chunk

        except Exception as e:
            logger.exception(f"Background streaming error: {e}")
            yield self._format_event("error", str(e))

        finally:
            if redis_client:
                await redis_client.aclose()

    async def _stream_from_redis(
        self,
        redis_client: redis.Redis,
        stream_key: str,
        task_id: str,
    ) -> AsyncIterator[str]:
        """
        Stream chunks from Redis stream.

        Args:
            redis_client: Redis client
            stream_key: Redis stream key
            task_id: Task ID for status checking

        Yields:
            SSE formatted chunks
        """
        last_id = "0"
        start_time = asyncio.get_event_loop().time()

        while True:
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > self.stream_timeout:
                logger.warning(f"Stream timeout for task {task_id}")
                break

            result = await redis_client.xread(
                streams={stream_key: last_id},
                count=100,
                block=self.DEFAULT_BLOCK_TIMEOUT,
            )

            if result:
                for stream_name, entries in result:
                    for entry_id, fields in entries:
                        entry_id_str = (
                            entry_id.decode() if isinstance(entry_id, bytes) else entry_id
                        )

                        chunk = fields.get(b"chunk") or fields.get("chunk")
                        if chunk:
                            chunk_str = chunk.decode() if isinstance(chunk, bytes) else chunk
                            yield chunk_str + "\n\n"

                            # Check for stream_end
                            if self._is_stream_end(chunk_str):
                                return

                        last_id = entry_id_str
            else:
                # Check task status on timeout
                task_status = await redis_client.get(f"task_status:{task_id}")
                if task_status and task_status not in [b"PENDING", b"pending"]:
                    # Read any remaining entries
                    await asyncio.sleep(0.5)
                    final_result = await redis_client.xread(
                        streams={stream_key: last_id},
                        count=100,
                        block=100,
                    )
                    if final_result:
                        for stream_name, entries in final_result:
                            for entry_id, fields in entries:
                                chunk = fields.get(b"chunk") or fields.get("chunk")
                                if chunk:
                                    chunk_str = (
                                        chunk.decode() if isinstance(chunk, bytes) else chunk
                                    )
                                    yield chunk_str + "\n\n"
                    break

    def _is_stream_end(self, chunk: str) -> bool:
        """Check if chunk is stream_end event."""
        try:
            if ": " in chunk:
                json_part = chunk.split(": ", 1)[1]
                event_data = json.loads(json_part)
                return event_data.get("type") == "stream_end"
        except Exception:
            pass
        return False

    def _format_event(self, event_type: str, content: Any) -> str:
        """Format an event as SSE."""
        event = {"type": event_type, "content": content}
        return f"{STREAM_TOKEN}: {json.dumps(event)}\n\n"

    async def resume_stream(
        self,
        task_id: str,
        last_event_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Resume streaming from a task.

        Use this to reconnect after page refresh or connection drop.

        Args:
            task_id: Task ID to resume
            last_event_id: Last received Redis entry ID (optional)

        Yields:
            SSE formatted chunks from where you left off
        """
        redis_stream_key = f"stream:task:{task_id}"
        redis_client = redis.from_url(self.redis_url, decode_responses=False)

        try:
            last_id = last_event_id or "0"
            start_time = asyncio.get_event_loop().time()

            while True:
                elapsed = asyncio.get_event_loop().time() - start_time
                if elapsed > self.stream_timeout:
                    break

                result = await redis_client.xread(
                    streams={redis_stream_key: last_id},
                    count=100,
                    block=self.DEFAULT_BLOCK_TIMEOUT,
                )

                if result:
                    for stream_name, entries in result:
                        for entry_id, fields in entries:
                            entry_id_str = (
                                entry_id.decode()
                                if isinstance(entry_id, bytes)
                                else entry_id
                            )

                            chunk = fields.get(b"chunk") or fields.get("chunk")
                            if chunk:
                                chunk_str = (
                                    chunk.decode() if isinstance(chunk, bytes) else chunk
                                )
                                yield chunk_str + "\n\n"

                                if self._is_stream_end(chunk_str):
                                    return

                            last_id = entry_id_str
                else:
                    # Check if task completed
                    task_status = await redis_client.get(f"task_status:{task_id}")
                    if task_status and task_status not in [b"PENDING", b"pending"]:
                        break

        finally:
            await redis_client.aclose()

    async def get_task_status(self, task_id: str) -> Optional[str]:
        """
        Get status of a streaming task.

        Args:
            task_id: Task ID

        Returns:
            Status string or None if not found
        """
        redis_client = redis.from_url(self.redis_url, decode_responses=True)
        try:
            return await redis_client.get(f"task_status:{task_id}")
        finally:
            await redis_client.aclose()

    async def stream_chunks_for_thread(
        self,
        thread_id: str,
    ) -> AsyncIterator[str]:
        """
        Stream chunks from Redis for a thread's active task.

        This method:
        1. Looks up the active task for the thread
        2. If found, streams chunks from Redis
        3. If no active task, yields error event

        Use this for client reconnection/resumption.

        Args:
            thread_id: Thread ID to stream chunks for

        Yields:
            SSE formatted chunks from Redis
        """
        # Get active task for thread
        task = await self.thread_service.get_active_task_for_thread(
            uuid.UUID(thread_id)
        )

        if not task:
            yield self._format_event("no_active_task", {
                "message": "No active task found for this thread",
                "thread_id": thread_id,
            })
            yield self._format_event("stream_end", "")
            return

        # Stream chunks for the active task
        async for chunk in self.resume_stream(str(task.id)):
            yield chunk
