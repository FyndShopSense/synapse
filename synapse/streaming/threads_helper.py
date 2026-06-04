"""
Threads helper for streaming service.

Provides message creation helpers for streaming operations.
"""

import uuid
from typing import Any, Dict, List, Optional

from synapse.chat.schemas import CreateMessageRequest, CreateThreadRequest
from synapse.chat.services import ThreadService
from synapse.core.logging import get_logger

logger = get_logger(__name__)


class ThreadsHelper:
    """
    Helper for thread/message operations during streaming.

    Wraps ThreadService for streaming-specific operations.
    """

    def __init__(self, thread_service: ThreadService):
        """
        Initialize threads helper.

        Args:
            thread_service: ThreadService instance
        """
        self.thread_service = thread_service

    async def create_thread_if_needed(
        self,
        thread_id: Optional[str],
        product: str,
        user_data: Dict[str, Any],
        title: Optional[str] = None,
    ) -> str:
        """
        Create a new thread or return existing thread ID.

        Args:
            thread_id: Existing thread ID (if any)
            product: Product identifier
            user_data: User data dictionary
            title: Optional thread title

        Returns:
            Thread ID (new or existing)
        """
        if thread_id:
            return thread_id

        user_id = user_data.get("user_id") or user_data.get("id")
        org_id = user_data.get("org_id")

        request = CreateThreadRequest(
            title=title or "New Conversation",
            product=product,
            user_id=user_id,
            org_id=org_id,
        )

        thread = await self.thread_service.create_thread(request)
        logger.info("thread_created", thread_id=str(thread.id))
        return str(thread.id)

    async def create_user_message(
        self,
        thread_id: str,
        content: str,
        product: str,
        user_data: Dict[str, Any],
        parent_message_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create a user message in a thread.

        Args:
            thread_id: Thread ID
            content: Message content
            product: Product identifier
            user_data: User data dictionary
            parent_message_id: Optional parent message for branching
            metadata: Optional message metadata

        Returns:
            Message ID
        """
        user_id = user_data.get("user_id") or user_data.get("id")

        if parent_message_id is None:
            thread = await self.thread_service.get_thread(uuid.UUID(thread_id))
            if thread and thread.last_message_id:
                parent_message_id = str(thread.last_message_id)

        request = CreateMessageRequest(
            role="user",
            content=content,
            product=product,
            thread_uuid=thread_id,
            parent_message_id=parent_message_id,
            meta=metadata,
        )

        message = await self.thread_service.create_thread_message(
            request,
            user_id=user_id,
        )
        logger.info("user_message_created", message_id=str(message.id))
        return str(message.id)

    async def create_assistant_message(
        self,
        thread_id: str,
        content: str,
        product: str,
        parent_message_id: Optional[str] = None,
        tool_calls: Optional[List[Dict[str, Any]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        Create an assistant message in a thread.

        Args:
            thread_id: Thread ID
            content: Message content
            product: Product identifier
            parent_message_id: Optional parent message for branching
            tool_calls: List of tool call data
            metadata: Optional message metadata

        Returns:
            Message ID
        """
        message_content: Any = content
        if tool_calls:
            message_content = {
                "text": content,
                "tool_calls": tool_calls,
            }

        request = CreateMessageRequest(
            role="assistant",
            content=message_content,
            product=product,
            thread_uuid=thread_id,
            parent_message_id=parent_message_id,
            meta=metadata,
        )

        message = await self.thread_service.create_thread_message(request)
        logger.info("assistant_message_created", message_id=str(message.id))
        return str(message.id)

    async def get_thread_messages(
        self,
        thread_id: str,
        last_message_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        Get messages from a thread formatted for agent input.

        Args:
            thread_id: Thread ID
            last_message_id: Message ID to trace conversation path to

        Returns:
            List of message dictionaries
        """
        last_id = uuid.UUID(last_message_id) if last_message_id else None
        messages = await self.thread_service.get_thread_messages(
            uuid.UUID(thread_id), last_message_id=last_id
        )

        result = []
        for msg in messages:
            content = msg.get("content", "")
            if isinstance(content, dict):
                content = content.get("text", str(content))

            result.append({
                "role": msg.get("role", "user"),
                "content": content,
            })

        return result
