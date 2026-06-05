"""
Direct streaming service for Synapse.

Runs agents directly without Temporal workflow orchestration.
Simpler setup, suitable for single-agent scenarios.
"""

import uuid
from typing import Any, AsyncIterator, Dict, Optional

from synapse.chat.services import ThreadService
from synapse.chat.schemas import CreateMessageRequest, CreateThreadRequest
from synapse.core.logging import get_logger
from synapse.core.exceptions import SynapseError, wrap_llm_error, ErrorCode
from synapse.streaming.agent_runner import AgentRunner, AgentRegistry
from synapse.streaming.schemas import QuestionSchema, StreamEventType
from synapse.streaming.utils import (
    AssistantMessageBuffer,
    format_assistant_message_created,
    format_error,
    format_stream_chunk,
    format_stream_end,
    format_stream_event,
    format_stream_start,
    format_thread_created,
    format_tool_start,
    format_tool_used,
    format_user_message_created,
    format_with_token,
)

logger = get_logger(__name__)


class DirectStreamingService:
    """
    Direct streaming service - runs agents in-process.

    No Temporal or Redis required. Suitable for:
    - Single agent execution
    - Simple chat scenarios
    - Development and testing

    Example:
        service = DirectStreamingService(
            thread_service=thread_service,
            agent_config={"model_name": "gpt-4o-mini", "openai_api_key": "..."},
        )

        async for event in service.stream_chat(question, user_data):
            yield event  # SSE formatted string
    """

    def __init__(
        self,
        thread_service: ThreadService,
        agent_config: Dict[str, Any],
    ):
        """
        Initialize direct streaming service.

        Args:
            thread_service: ThreadService for message operations
            agent_config: Configuration passed to agents
        """
        self.thread_service = thread_service
        self.agent_config = agent_config
        self._agent_runner: Optional[AgentRunner] = None

    @property
    def agent_runner(self) -> AgentRunner:
        """Get or create agent runner."""
        if self._agent_runner is None:
            self._agent_runner = AgentRunner(self.agent_config)
        return self._agent_runner

    def _parse_user_id(self, user_data: Dict[str, Any]) -> Optional[str]:
        """Extract user_id from user_data."""
        user_id = user_data.get("user_id")
        return str(user_id) if user_id is not None else None

    async def stream_chat(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> AsyncIterator[str]:
        """
        Stream chat response.

        Main entry point for streaming. External services just call this
        with a question and user data.

        Uses AssistantMessageBuffer to accumulate streaming events as structured
        content blocks, which are then saved to the assistant message in DB.

        Args:
            question: Question input with message, agent_name, etc.
            user_data: User data dict (user_id, org_id, email, etc.)

        Yields:
            SSE formatted event strings
        """
        thread_id = None
        user_message_id = None
        message_buffer = AssistantMessageBuffer()

        try:
            thread_id = await self._ensure_thread(question, user_data)
            if not question.thread_id:
                yield format_thread_created(thread_id)

            user_message_id = await self._create_user_message(
                thread_id=thread_id,
                question=question,
                user_data=user_data,
            )
            yield format_user_message_created(user_message_id)

            messages = await self._get_conversation_messages(
                thread_id, last_message_id=user_message_id
            )

            agent_name = question.agent_name or question.agent_type
            yield format_stream_start(agent_name)

            async for event in self.agent_runner.run_agent_streaming(
                agent_name=agent_name,
                messages=messages,
                request_id=question.metadata.get("request_id") if question.metadata else None,
            ):
                formatted = self._format_event_to_sse(event)
                if formatted:
                    yield formatted

                buffer_event = self._convert_to_buffer_event(event)
                if buffer_event:
                    message_buffer.process_event(buffer_event)

            yield format_stream_end()

            if not message_buffer.is_empty():
                assistant_id = await self._create_assistant_message(
                    thread_id=thread_id,
                    content=message_buffer.get_json_content(),
                    question=question,
                    parent_message_id=user_message_id,
                )
                yield format_assistant_message_created(assistant_id)

        except Exception as e:
            logger.error(
                "streaming_error",
                error=str(e),
                thread_id=thread_id,
                agent_name=question.agent_name or question.agent_type,
            )

            # Convert to SynapseError if possible
            if isinstance(e, SynapseError):
                synapse_error = e
            else:
                synapse_error = wrap_llm_error(
                    e,
                    model_name=question.model or "unknown",
                    provider=question.model_provider or "unknown"
                )

            error_event = {
                "type": "error",
                "name": synapse_error.code.value,
                "content": synapse_error.message,
                "details": synapse_error.details,
            }
            message_buffer.process_event(error_event)
            yield format_error(
                synapse_error.message,
                name=synapse_error.code.value,
                details=synapse_error.details
            )

            if not message_buffer.is_empty():
                await self._create_assistant_message(
                    thread_id=thread_id,
                    content=message_buffer.get_json_content(),
                    question=question,
                    parent_message_id=user_message_id,
                )

    async def _ensure_thread(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> str:
        """Create thread if needed, return thread ID."""
        if question.thread_id:
            return question.thread_id

        thread = await self.thread_service.create_thread(
            CreateThreadRequest(
                title=question.message[:50] if question.message else "New Chat",
                product=question.product,
                user_id=user_data.get("user_id"),
                org_id=user_data.get("org_id"),
                user_email=user_data.get("email"),
                agent_type=question.agent_type,
                meta=question.metadata,
            )
        )
        return str(thread.id)

    async def _resolve_parent_message_id(
        self,
        thread_id: str,
        parent_message_id: Optional[str],
    ) -> Optional[str]:
        """Chain to the thread's last message when no explicit parent is set."""
        if parent_message_id or not thread_id:
            return parent_message_id

        thread = await self.thread_service.get_thread(uuid.UUID(thread_id))
        if thread and thread.last_message_id:
            return str(thread.last_message_id)
        return None

    async def _create_user_message(
        self,
        thread_id: str,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> str:
        """Create user message, return message ID."""
        parent_message_id = await self._resolve_parent_message_id(
            thread_id, question.parent_message_id
        )
        message = await self.thread_service.create_thread_message(
            CreateMessageRequest(
                role="user",
                content=question.message,
                product=question.product,
                thread_uuid=thread_id,
                parent_message_id=parent_message_id,
                metadata=question.metadata,
            ),
            user_id=self._parse_user_id(user_data),
            org_id=user_data.get("org_id"),
            email=user_data.get("email"),
        )
        return str(message.id)

    async def _create_assistant_message(
        self,
        thread_id: str,
        content: Any,
        question: QuestionSchema,
        parent_message_id: Optional[str] = None,
    ) -> str:
        """
        Create assistant message, return message ID.

        Args:
            thread_id: Thread ID
            content: Message content - can be string or list of content blocks
            question: Original question schema
            parent_message_id: Parent message ID for threading

        Returns:
            Created message ID as string
        """
        message = await self.thread_service.create_thread_message(
            CreateMessageRequest(
                role="assistant",
                content=content,
                product=question.product,
                thread_uuid=thread_id,
                parent_message_id=parent_message_id,
                metadata={
                    "agent_name": question.agent_name or question.agent_type,
                    "model": question.model,
                },
            )
        )

        await self.thread_service.update_last_message_id(
            thread_id=uuid.UUID(thread_id),
            message_id=message.id,
        )

        return str(message.id)

    async def _get_conversation_messages(
        self,
        thread_id: str,
        last_message_id: Optional[str] = None,
    ) -> list:
        """Get conversation history formatted for agents."""
        last_id = uuid.UUID(last_message_id) if last_message_id else None
        messages = await self.thread_service.get_thread_messages(
            uuid.UUID(thread_id), last_message_id=last_id
        )
        return [
            {"role": msg.get("role", "user"), "content": self._extract_text_content(msg.get("content", ""))}
            for msg in messages
        ]

    def _extract_text_content(self, content: Any) -> str:
        """
        Extract plain text from message content for LLM consumption.

        Handles various content formats:
        - String: return as-is
        - List of content blocks: extract text from streaming/supervisor_streaming blocks
        - Dict: extract text or content field

        Args:
            content: Raw content from database (string, list, or dict)

        Returns:
            Plain text string suitable for LLM APIs
        """
        if content is None:
            return ""

        if isinstance(content, str):
            return content

        if isinstance(content, list):
            text_parts = []
            for block in content:
                if isinstance(block, dict):
                    block_type = block.get("type", "")
                    # Extract text from streaming-type blocks
                    if block_type in ("streaming", "supervisor_streaming", "text", None):
                        block_content = block.get("content", "")
                        if isinstance(block_content, str):
                            text_parts.append(block_content)
                    # Skip tool blocks, consolidated_data, agentUsed, etc.
                elif isinstance(block, str):
                    text_parts.append(block)
            return "".join(text_parts)

        if isinstance(content, dict):
            # Handle single dict with content or text field
            if "text" in content:
                return content["text"]
            if "content" in content and isinstance(content["content"], str):
                return content["content"]

        return str(content)

    def _format_event_to_sse(self, event: Dict[str, Any]) -> Optional[str]:
        """Convert internal event to SSE string."""
        event_type = event.get("type")

        if event_type == StreamEventType.STREAM:
            content = event.get("content", "")
            if content:
                return format_stream_chunk(content)

        elif event_type == StreamEventType.TOOL_START:
            data = event.get("data", {})
            return format_tool_start(
                data.get("name", ""),
                data.get("input", {}),
            )

        elif event_type == StreamEventType.TOOL_USED:
            data = event.get("data", {})
            return format_tool_used(
                data.get("name", ""),
                data.get("output"),
            )

        elif event_type == StreamEventType.AGENT_USED:
            data = event.get("data", {})
            return format_stream_event(
                StreamEventType.AGENT_USED,
                {"name": data.get("name", ""), "tip": data.get("tip", "")},
            )

        return None

    def _convert_to_buffer_event(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Convert internal streaming event to buffer event format.

        Maps the internal event format to the format expected by
        AssistantMessageBuffer for accumulating structured content blocks.

        Handles both:
        - Normalized events from agent runner (type: StreamEventType)
        - Raw JSON strings from ai-genetic agents (already formatted)

        Args:
            event: Internal streaming event

        Returns:
            Buffer event dict or None if event should be skipped
        """
        import json

        event_type = event.get("type")

        if event_type == StreamEventType.STREAM:
            content = event.get("content", "")

            # Check if content is a JSON string from ai-genetic agent
            # Format: {"message": {}, "name": "...", "type": "streaming/supervisor_streaming", "content": "...", "detail": {}}
            if isinstance(content, str) and content.startswith("{"):
                try:
                    parsed = json.loads(content)
                    # This is an ai-genetic formatted event, use it directly
                    if isinstance(parsed, dict) and "type" in parsed:
                        return parsed
                except json.JSONDecodeError:
                    pass

            # Plain text content
            return {
                "type": "streaming",
                "content": content,
            }

        elif event_type == StreamEventType.TOOL_START:
            data = event.get("data", {})
            return {
                "type": "toolStart",
                "name": data.get("name", ""),
                "tip": data.get("tip", ""),
                "detail": {"content": data.get("input", {})},
                "run_id": data.get("run_id"),
                "message": {
                    "param": data.get("param", ""),
                    "action": data.get("action", ""),
                },
            }

        elif event_type == StreamEventType.TOOL_USED:
            data = event.get("data", {})
            return {
                "type": "toolUsed",
                "name": data.get("name", ""),
                "tip": data.get("tip", ""),
                "detail": {"content": data.get("output")},
                "run_id": data.get("run_id"),
                "call_id": data.get("call_id"),
                "message": {
                    "param": data.get("param", ""),
                    "action": data.get("action", ""),
                },
            }

        elif event_type == StreamEventType.AGENT_USED:
            data = event.get("data", {})
            return {
                "type": "agentUsed",
                "name": data.get("name", ""),
                "tip": data.get("tip", ""),
                "detail": {},
                "run_id": data.get("run_id"),
                "message": {},
            }

        return None

    async def invoke_chat(
        self,
        question: QuestionSchema,
        user_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Non-streaming chat invocation.

        Args:
            question: Question input
            user_data: User data dict

        Returns:
            Response dict with thread_id, message_id, content
        """
        thread_id = await self._ensure_thread(question, user_data)
        user_message_id = await self._create_user_message(
            thread_id=thread_id,
            question=question,
            user_data=user_data,
        )

        messages = await self._get_conversation_messages(
            thread_id, last_message_id=user_message_id
        )

        agent_name = question.agent_name or question.agent_type
        result = await self.agent_runner.invoke_agent(
            agent_name=agent_name,
            messages=messages,
        )

        content = ""
        if isinstance(result, dict):
            content = result.get("content", str(result))
        else:
            content = str(result)

        assistant_id = await self._create_assistant_message(
            thread_id=thread_id,
            content=content,
            question=question,
            parent_message_id=user_message_id,
        )

        return {
            "success": True,
            "thread_id": thread_id,
            "message_id": assistant_id,
            "content": content,
            "agent_name": agent_name,
        }

    async def get_thread_history(
        self,
        thread_id: str,
    ) -> Dict[str, Any]:
        """
        Get conversation history for a thread.

        Use this to restore chat state after page refresh.

        Args:
            thread_id: Thread ID to get history for

        Returns:
            Dict with thread info and messages
        """
        try:
            messages = await self.thread_service.get_thread_messages(thread_id)
            thread = await self.thread_service.get_thread(thread_id)

            return {
                "success": True,
                "thread_id": thread_id,
                "title": thread.title if thread else None,
                "messages": [
                    {
                        "id": str(msg.get("id", "")),
                        "role": msg.get("role", "user"),
                        "content": msg.get("content", ""),
                        "created_at": msg.get("created_at"),
                        "metadata": msg.get("metadata", {}),
                    }
                    for msg in messages
                ],
            }
        except Exception as e:
            logger.error("get_thread_history_error", error=str(e), thread_id=thread_id)
            return {
                "success": False,
                "error": str(e),
                "thread_id": thread_id,
                "messages": [],
            }

    async def get_thread_messages(
        self,
        thread_id: str,
        request_identifier: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get thread messages in the target API format.

        Returns messages formatted with:
        - uuid (instead of id)
        - content as array of content blocks
        - reaction object
        - metadata object
        - active_task status

        Args:
            thread_id: Thread ID to get messages for
            request_identifier: Optional identifier for the response

        Returns:
            Response dict matching the target API format:
            {
                "identifier": "...",
                "success": true,
                "message": null,
                "errors": null,
                "data": {
                    "thread_messages": [...],
                    "active_task": false
                },
                "code": 200
            }
        """
        try:
            response = await self.thread_service.get_thread_messages_response(
                thread_id=uuid.UUID(thread_id),
                request_identifier=request_identifier,
            )
            return response.model_dump()
        except Exception as e:
            logger.error(
                "get_thread_messages_error",
                error=str(e),
                thread_id=thread_id,
            )
            return {
                "identifier": request_identifier or str(uuid.uuid4()),
                "success": False,
                "message": str(e),
                "errors": [str(e)],
                "data": {
                    "thread_messages": [],
                    "active_task": False,
                },
                "code": 500,
            }

    async def get_threads(
        self,
        user_id: str,
        product: str,
        page: int = 1,
        page_size: int = 25,
        org_id: Optional[str] = None,
        query: Optional[str] = None,
        agent_type: Optional[str] = None,
        request_identifier: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get threads list in the target API format.

        Args:
            user_id: User ID to filter by
            product: Product name to filter by
            page: Page number (default 1)
            page_size: Items per page (default 25)
            org_id: Optional organization ID to filter by
            query: Optional search query
            agent_type: Optional agent type filter
            request_identifier: Optional identifier for the response

        Returns:
            Response dict matching target API format:
            {
                "identifier": "...",
                "success": true,
                "data": {
                    "threads": [...],
                    "pagination": {...}
                },
                "code": 200
            }
        """
        from synapse.chat.schemas import ThreadQueryParams

        try:
            query_params = ThreadQueryParams(
                product=product,
                page=page,
                page_size=page_size,
                query=query,
                agent_type=agent_type,
            )

            response = await self.thread_service.get_threads_response(
                user_id=user_id,
                query_params=query_params,
                org_id=org_id,
                request_identifier=request_identifier,
            )
            return response.model_dump()
        except Exception as e:
            logger.error(
                "get_threads_error",
                error=str(e),
                user_id=user_id,
            )
            return {
                "identifier": request_identifier or str(uuid.uuid4()),
                "success": False,
                "message": str(e),
                "errors": [str(e)],
                "data": {
                    "threads": [],
                    "pagination": {
                        "current_page": page,
                        "page_size": page_size,
                        "has_next": False,
                    },
                },
                "code": 500,
            }

    @classmethod
    def list_available_agents(cls) -> Dict[str, str]:
        """List all available agents."""
        return AgentRegistry.list_agents()
