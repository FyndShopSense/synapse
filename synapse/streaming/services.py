"""
Streaming service for Synapse.

Main orchestrator for streaming chat operations.
"""

import time
import uuid
from typing import Any, AsyncIterator, Dict, Optional, Protocol, runtime_checkable

from synapse.chat.services import ThreadService
from synapse.core.logging import get_logger
from synapse.streaming.exceptions import StreamingError, StreamingTimeoutError
from synapse.streaming.redis_client import RedisClient
from synapse.streaming.schemas import QuestionSchema, StreamingTaskInput
from synapse.streaming.temporal.client import StreamingWorkflowClient, TemporalClient
from synapse.streaming.threads_helper import ThreadsHelper
from synapse.streaming.schemas import STREAM_TOKEN
from synapse.streaming.utils import (
    format_assistant_message_created,
    format_error,
    format_stream_chunk,
    format_stream_end,
    format_stream_start,
    format_thread_created,
    format_tool_start,
    format_tool_used,
    format_user_message_created,
    format_with_token,
    parse_redis_chunk,
)

logger = get_logger(__name__)


@runtime_checkable
class StreamingServiceProtocol(Protocol):
    """Protocol for streaming service implementations."""

    async def stream_chat(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> AsyncIterator[str]:
        """Stream chat response."""
        ...


class StreamingService:
    """
    DEPRECATED: Use DirectStreamingService instead.

    This Temporal/Redis-based streaming service is kept for reference only.
    DirectStreamingService provides the same functionality without requiring
    Temporal or Redis infrastructure.

    Example (use DirectStreamingService instead):
        service = DirectStreamingService(thread_service, agent_config)
        async for event in service.stream_chat(question, user_data):
            yield event
    """

    DEFAULT_STREAM_TIMEOUT = 300
    DEFAULT_READ_BLOCK_MS = 1000
    DEFAULT_STREAM_EXPIRY = 3600

    def __init__(
        self,
        thread_service: ThreadService,
        redis_client: RedisClient,
        temporal_client: TemporalClient,
        task_queue: str = "streaming-tasks",
        stream_timeout: int = DEFAULT_STREAM_TIMEOUT,
        stream_expiry: int = DEFAULT_STREAM_EXPIRY,
    ):
        """
        Initialize streaming service.

        Args:
            thread_service: ThreadService for message operations
            redis_client: Redis client for streaming
            temporal_client: Temporal client for workflows
            task_queue: Temporal task queue name
            stream_timeout: Timeout for stream reading (seconds)
            stream_expiry: Redis stream expiry (seconds)
        """
        self.thread_service = thread_service
        self.redis_client = redis_client
        self.temporal_client = temporal_client
        self.task_queue = task_queue
        self.stream_timeout = stream_timeout
        self.stream_expiry = stream_expiry
        self._threads_helper: Optional[ThreadsHelper] = None
        self._workflow_client: Optional[StreamingWorkflowClient] = None

    @property
    def threads_helper(self) -> ThreadsHelper:
        """Get threads helper."""
        if self._threads_helper is None:
            self._threads_helper = ThreadsHelper(self.thread_service)
        return self._threads_helper

    @property
    def workflow_client(self) -> StreamingWorkflowClient:
        """Get workflow client."""
        if self._workflow_client is None:
            self._workflow_client = StreamingWorkflowClient(
                self.temporal_client,
                task_queue=self.task_queue,
            )
        return self._workflow_client

    async def stream_chat(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> AsyncIterator[str]:
        """
        Stream chat response.

        Main entry point for streaming chat operations.

        Args:
            question: Question input schema
            user_data: User data dictionary

        Yields:
            SSE formatted events
        """
        stream_key = f"stream:{uuid.uuid4()}"

        try:
            thread_id = await self.threads_helper.create_thread_if_needed(
                thread_id=question.thread_id,
                product=question.product,
                user_data=user_data,
                title=question.message[:50] if question.message else None,
            )

            if not question.thread_id:
                yield format_thread_created(thread_id)

            message_id = await self.threads_helper.create_user_message(
                thread_id=thread_id,
                content=question.message,
                product=question.product,
                user_data=user_data,
                parent_message_id=question.parent_message_id,
                metadata=question.metadata,
            )
            yield format_user_message_created(message_id)

            task_input = StreamingTaskInput(
                thread_id=thread_id,
                message_id=message_id,
                agent_type=question.agent_type,
                model=question.model,
                product=question.product,
                user_data=user_data,
                stream_key=stream_key,
                metadata=question.metadata,
            )

            await self.workflow_client.start_streaming_workflow(task_input)

            async for event in self._read_stream(stream_key):
                yield event

        except Exception as e:
            logger.error("streaming_error", error=str(e))
            yield format_error(str(e))

        finally:
            await self.redis_client.expire(stream_key, self.stream_expiry)

    async def _read_stream(self, stream_key: str) -> AsyncIterator[str]:
        """
        Read events from Redis stream.

        Args:
            stream_key: Redis stream key

        Yields:
            SSE formatted events
        """
        last_id = "0-0"
        start_time = time.time()

        while True:
            if time.time() - start_time > self.stream_timeout:
                raise StreamingTimeoutError(
                    f"Stream timeout after {self.stream_timeout}s"
                )

            results = await self.redis_client.xread_direct(
                {stream_key: last_id},
                count=100,
                block=self.DEFAULT_READ_BLOCK_MS,
            )

            if not results:
                continue

            for stream_name, entries in results:
                for entry_id, data in entries:
                    last_id = entry_id.decode() if isinstance(entry_id, bytes) else entry_id
                    chunk = parse_redis_chunk(data)

                    event = self._format_chunk(chunk)
                    if event:
                        yield event

                    if chunk.get("type") == "end":
                        return

    def _format_chunk(self, chunk: Dict[str, Any]) -> Optional[str]:
        """
        Format a Redis chunk as SSE event.

        Args:
            chunk: Parsed Redis chunk

        Returns:
            SSE formatted string or None
        """
        chunk_type = chunk.get("type", "")

        if chunk_type == "stream_start":
            data = chunk.get("data", {})
            return format_stream_start(data.get("agent_type", ""))

        if chunk_type == "stream":
            content = chunk.get("content", "")
            if content:
                return format_stream_chunk(content)
            return None

        if chunk_type == "stream_end":
            return format_stream_end()

        if chunk_type == "tool_start":
            data = chunk.get("data", {})
            return format_tool_start(
                data.get("name", ""),
                data.get("input", {}),
            )

        if chunk_type == "tool_used":
            data = chunk.get("data", {})
            return format_tool_used(
                data.get("name", ""),
                data.get("output"),
            )

        if chunk_type == "error":
            content = chunk.get("content", "Unknown error")
            return format_error(content)

        if chunk_type == "end":
            data = chunk.get("data", {})
            assistant_id = data.get("assistant_message_id")
            if assistant_id:
                return format_assistant_message_created(assistant_id)
            return None

        return None

    async def start_chat_in_background(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> Dict[str, str]:
        """
        Start chat processing in background without streaming.

        Useful for async/webhook-based integrations.

        Args:
            question: Question input schema
            user_data: User data dictionary

        Returns:
            Dictionary with thread_id, message_id, stream_key
        """
        stream_key = f"stream:{uuid.uuid4()}"

        thread_id = await self.threads_helper.create_thread_if_needed(
            thread_id=question.thread_id,
            product=question.product,
            user_data=user_data,
        )

        message_id = await self.threads_helper.create_user_message(
            thread_id=thread_id,
            content=question.message,
            product=question.product,
            user_data=user_data,
            parent_message_id=question.parent_message_id,
            metadata=question.metadata,
        )

        task_input = StreamingTaskInput(
            thread_id=thread_id,
            message_id=message_id,
            agent_type=question.agent_type,
            model=question.model,
            product=question.product,
            user_data=user_data,
            stream_key=stream_key,
            metadata=question.metadata,
        )

        await self.workflow_client.start_streaming_workflow(task_input)

        return {
            "thread_id": thread_id,
            "message_id": message_id,
            "stream_key": stream_key,
        }

    async def resume_stream(
        self,
        stream_key: str,
        last_event_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Resume reading from an existing stream.

        Use this to reconnect after page refresh or connection drop.
        The stream_key is returned from start_chat_in_background or
        can be stored client-side during initial stream_chat.

        Args:
            stream_key: Redis stream key (e.g., "stream:uuid")
            last_event_id: Last received event ID to resume from (e.g., "1234567890123-0")
                          If None, reads from beginning of stream.

        Yields:
            SSE formatted events from where you left off
        """
        try:
            async for event in self._read_stream_from(stream_key, last_event_id):
                yield event
        except Exception as e:
            logger.error("resume_stream_error", error=str(e), stream_key=stream_key)
            yield format_error(str(e))

    async def _read_stream_from(
        self,
        stream_key: str,
        last_event_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Read events from Redis stream starting from a specific ID.

        Args:
            stream_key: Redis stream key
            last_event_id: Event ID to start after (exclusive). Use "0-0" for beginning.

        Yields:
            SSE formatted events
        """
        # Start from beginning if no last_event_id provided
        last_id = last_event_id or "0-0"
        start_time = time.time()

        while True:
            if time.time() - start_time > self.stream_timeout:
                raise StreamingTimeoutError(
                    f"Stream timeout after {self.stream_timeout}s"
                )

            results = await self.redis_client.xread_direct(
                {stream_key: last_id},
                count=100,
                block=self.DEFAULT_READ_BLOCK_MS,
            )

            if not results:
                continue

            for stream_name, entries in results:
                for entry_id, data in entries:
                    last_id = entry_id.decode() if isinstance(entry_id, bytes) else entry_id
                    chunk = parse_redis_chunk(data)

                    event = self._format_chunk(chunk)
                    if event:
                        # Include event_id in response for client to track
                        yield f"{event}\n"

                    if chunk.get("type") == "end":
                        return

    async def get_stream_status(
        self,
        stream_key: str,
    ) -> Dict[str, Any]:
        """
        Get status of a stream.

        Args:
            stream_key: Redis stream key

        Returns:
            Dict with stream status info
        """
        try:
            # Check if stream exists and get info
            info = await self.redis_client.xinfo_stream(stream_key)
            return {
                "exists": True,
                "length": info.get("length", 0),
                "first_entry": info.get("first-entry"),
                "last_entry": info.get("last-entry"),
            }
        except Exception:
            return {
                "exists": False,
                "length": 0,
            }

    async def stream_chunks_for_thread(
        self,
        thread_id: str,
        task_id: Optional[str] = None,
    ) -> AsyncIterator[str]:
        """
        Stream chunks from Redis for a given thread ID if there's an active task.

        This is used to resume streaming after page refresh or reconnection.
        The method checks for an active task and streams its chunks from Redis.

        Args:
            thread_id: The thread ID to stream chunks for
            task_id: Optional task ID (if known). If not provided, will lookup active task.

        Yields:
            Token-prefixed streaming events

        Stream Events:
            - Content chunks from the active task
            - no_active_task: When no active task exists for thread
            - stream_end: Final event to close the connection
        """
        # If no task_id provided, we need to look it up
        # This requires ThreadService - caller should provide task_id if possible
        if not task_id:
            yield format_with_token({
                "type": "no_active_task",
                "content": "No task_id provided. Use the task_id from start_chat_in_background response.",
                "thread_id": thread_id,
            })
            yield format_stream_end()
            return

        try:
            async for chunk in self._stream_task_chunks(task_id):
                yield chunk
        except Exception as e:
            logger.error("stream_chunks_error", error=str(e), thread_id=thread_id)
            yield format_error(str(e))

    async def _stream_task_chunks(
        self,
        task_id: str,
        max_wait_time: int = 600,
        block_timeout: int = 15000,
    ) -> AsyncIterator[str]:
        """
        Stream chunks from Redis Streams using blocking reads (XREAD BLOCK).

        This eliminates polling and reduces CPU usage.
        Follows the same pattern as Cortex's stream_task_chunks.

        Args:
            task_id: The task ID to stream chunks for
            max_wait_time: Maximum time to wait for stream completion (seconds)
            block_timeout: Block timeout for XREAD (milliseconds)

        Yields:
            Token-prefixed chunks from Redis Stream
        """
        import asyncio
        import json

        redis_stream_key = f"stream:task:{task_id}"

        # Start from '0' to read all chunks from beginning
        # Prevents race condition where chunks are written before first XREAD
        last_id = '0'

        start_time = asyncio.get_event_loop().time()

        while True:
            # Check for timeout
            elapsed_time = asyncio.get_event_loop().time() - start_time
            if elapsed_time > max_wait_time:
                logger.warning(f"Timeout reached for task {task_id} after {elapsed_time}s")
                break

            # Check task status from Redis
            task_status = await self.redis_client.get(f"task_status:{task_id}")

            try:
                result = await self.redis_client.xread_direct(
                    streams={redis_stream_key: last_id},
                    count=100,
                    block=block_timeout,
                )

                if result:
                    for stream_key, entries in result:
                        for entry_id, fields in entries:
                            # Decode entry_id
                            entry_id_str = entry_id.decode() if isinstance(entry_id, bytes) else entry_id

                            # Extract the chunk - check for 'chunk' key first (pre-formatted)
                            # or parse from fields
                            chunk_data = fields.get(b'chunk') or fields.get('chunk')
                            if chunk_data:
                                chunk = chunk_data.decode() if isinstance(chunk_data, bytes) else chunk_data
                                yield chunk + "\n"
                            else:
                                # Parse from individual fields
                                parsed = parse_redis_chunk(fields)
                                formatted = self._format_chunk(parsed)
                                if formatted:
                                    yield formatted + "\n"

                            last_id = entry_id_str

                            # Check if this is the terminal event (stream_end)
                            try:
                                if chunk_data:
                                    chunk_str = chunk_data.decode() if isinstance(chunk_data, bytes) else chunk_data
                                    # Format: "{stream_token}: {json_data}"
                                    if ': ' in chunk_str:
                                        json_part = chunk_str.split(': ', 1)[1]
                                        event_data = json.loads(json_part)
                                        if event_data.get('type') == 'stream_end':
                                            logger.info(f"stream_end received for task {task_id}")
                                            return
                            except Exception:
                                pass
                else:
                    # Timeout - no new data within block period
                    if task_status and task_status not in ['pending', 'PENDING']:
                        logger.info(f"Task {task_id} status is {task_status}, checking final entries")
                        await asyncio.sleep(0.5)
                        # One more non-blocking read for any remaining entries
                        final_result = await self.redis_client.xread_direct(
                            streams={redis_stream_key: last_id},
                            count=100,
                            block=100,
                        )
                        if final_result:
                            for stream_key, entries in final_result:
                                for entry_id, fields in entries:
                                    chunk_data = fields.get(b'chunk') or fields.get('chunk')
                                    if chunk_data:
                                        chunk = chunk_data.decode() if isinstance(chunk_data, bytes) else chunk_data
                                        yield chunk + "\n"
                        break

            except Exception as e:
                logger.error(f"Error reading stream for task {task_id}: {e}")
                yield format_error(str(e)) + "\n"
                break

        # Ensure stream_end is sent
        yield format_stream_end() + "\n"

    async def __aenter__(self) -> "StreamingService":
        """Async context manager entry."""
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        pass
