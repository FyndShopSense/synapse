"""
Data Access Objects for Synapse Chat module.

Provides database operations for SynapseThread, SynapseThreadMessage, and SynapseTask entities.
"""

from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, update, delete, and_, func, desc

from synapse.core.base_dao import BaseDAO
from synapse.chat.models import (
    SynapseThread,
    SynapseThreadMessage,
    SynapseTask,
    SynapseTaskStatus,
    SynapseAgentType,
)
from synapse.chat.schemas import ThreadSchema, ThreadMessageSchema
from synapse.chat.exceptions import ThreadUpdateError, ThreadMessageNotFoundError


class ThreadDAO(BaseDAO):
    """
    Data Access Object for SynapseThread operations.
    """

    def __init__(self, session):
        super().__init__(session=session, db_model=SynapseThread)

    async def get_thread_by_id(self, thread_id: UUID) -> Optional[ThreadSchema]:
        """
        Retrieve a thread by its UUID.

        Args:
            thread_id: Unique identifier of the thread

        Returns:
            ThreadSchema if found, None otherwise
        """
        query = select(SynapseThread).where(SynapseThread.id == thread_id)
        result = await self._execute_query(query)
        thread = result.scalar_one_or_none()
        return ThreadSchema.model_validate(thread) if thread else None

    async def update_thread(self, thread_uuid: UUID, update_values_dict: dict):
        """
        Update a thread with new values.

        Args:
            thread_uuid: Unique identifier of the thread
            update_values_dict: Dictionary of fields to update

        Returns:
            Update result

        Raises:
            ThreadUpdateError: If thread not found
        """
        update_query = (
            update(SynapseThread)
            .where(SynapseThread.id == thread_uuid)
            .values(**update_values_dict)
        )
        result = await self._execute_query(update_query)
        if result.rowcount == 0:
            raise ThreadUpdateError(str(thread_uuid), "Thread not found")
        return result

    async def get_thread_messages(
        self,
        thread_id: UUID,
        filters: Optional[dict] = None,
        sort: bool = False
    ) -> List[ThreadMessageSchema]:
        """
        Retrieve all messages for a specific thread.

        Args:
            thread_id: Unique identifier of the thread
            filters: Optional filters (e.g., roles)
            sort: Whether to sort by created_at

        Returns:
            List of ThreadMessageSchema
        """
        query = select(SynapseThreadMessage).where(SynapseThreadMessage.thread_uuid == thread_id)

        if filters and filters.get("roles"):
            query = query.where(SynapseThreadMessage.role.in_(filters["roles"]))

        if sort:
            query = query.order_by(SynapseThreadMessage.created_at)
        else:
            query = query.order_by(SynapseThreadMessage.created_at)

        result = await self._execute_query(query)
        messages = result.scalars().all()

        validated_messages = []
        for message in messages:
            message_dict = {
                "id": message.id,
                "thread_uuid": message.thread_uuid,
                "parent_message_id": message.parent_message_id,
                "content": message.content,
                "role": message.role.value if hasattr(message.role, 'value') else message.role,
                "prompt_details": message.prompt_details,
                "images": message.images,
                "user_query": message.user_query,
                "meta_data": message.meta_data if hasattr(message, "meta_data") else {},
                "created_at": message.created_at,
                "updated_at": message.updated_at,
            }
            validated_messages.append(ThreadMessageSchema.model_validate(message_dict))

        return validated_messages

    async def get_threads_with_pagination(
        self,
        user_id: str,
        product: str,
        page: int,
        page_size: int,
        query: Optional[str] = None,
        org_id: Optional[str] = None,
        agent_type: Optional[str] = None,
    ) -> dict:
        """
        Retrieve threads with pagination support.

        Args:
            user_id: User ID to filter by
            product: Product to filter by
            page: Page number
            page_size: Items per page
            query: Search query for title
            org_id: Organization ID to filter by
            agent_type: Agent type to filter by

        Returns:
            Dictionary with threads and pagination info
        """
        base_query = (
            select(SynapseThread, SynapseTask.status.label("task_status"))
            .outerjoin(
                SynapseTask,
                and_(
                    SynapseThread.id == SynapseTask.thread_id,
                    SynapseTask.status == SynapseTaskStatus.PENDING.value
                )
            )
            .where(
                and_(
                    SynapseThread.user_id == user_id,
                    func.lower(SynapseThread.product) == product.lower(),
                )
            )
        )

        if org_id:
            base_query = base_query.where(SynapseThread.org_id == org_id)
        else:
            base_query = base_query.where(SynapseThread.org_id.is_(None))

        if agent_type:
            agent_type_enum = SynapseAgentType(agent_type.lower())
            base_query = base_query.where(SynapseThread.agent_type == agent_type_enum)

        if query:
            base_query = base_query.where(SynapseThread.title.ilike(f"%{query}%"))

        base_query = base_query.order_by(desc(SynapseThread.updated_at))

        if page_size > 0:
            offset = (page - 1) * page_size
            base_query = base_query.offset(offset).limit(page_size + 1)

        result = await self._execute_query(base_query)
        raw_results = result.all()

        has_next = len(raw_results) > page_size
        results = raw_results[:page_size]

        threads_with_status = []
        for thread, task_status in results:
            thread_data = {
                "id": thread.id,
                "title": thread.title,
                "product": thread.product,
                "user_id": thread.user_id,
                "created_at": thread.created_at,
                "updated_at": thread.updated_at,
                "last_message_id": thread.last_message_id,
                "meta": thread.meta or {},
                "org_id": thread.org_id,
                "agent_type": thread.agent_type.value if thread.agent_type else None,
                "task_status": task_status,
            }
            threads_with_status.append(thread_data)

        return {
            "threads": threads_with_status,
            "pagination": {
                "current_page": page,
                "page_size": page_size,
                "has_next": has_next,
            },
        }

    async def delete_thread(self, thread_id: UUID) -> None:
        """
        Delete a thread by its UUID.

        Args:
            thread_id: Unique identifier of the thread
        """
        query = select(SynapseThread).where(SynapseThread.id == thread_id)
        result = await self._execute_query(query)
        thread = result.scalar_one_or_none()
        if thread:
            await self.session.delete(thread)
            await self.session.commit()


class ThreadMessageDAO(BaseDAO):
    """
    Data Access Object for SynapseThreadMessage operations.
    """

    def __init__(self, session):
        super().__init__(session, SynapseThreadMessage)

    async def get_message_by_id(self, message_id: UUID) -> Optional[ThreadMessageSchema]:
        """
        Get a message by its ID.

        Args:
            message_id: Unique identifier of the message

        Returns:
            ThreadMessageSchema if found, None otherwise
        """
        query = select(SynapseThreadMessage).where(SynapseThreadMessage.id == message_id)
        result = await self._execute_query(query)
        message = result.scalar_one_or_none()

        if message:
            message_dict = {
                "id": message.id,
                "thread_uuid": message.thread_uuid,
                "parent_message_id": message.parent_message_id,
                "content": message.content,
                "role": message.role.value if hasattr(message.role, 'value') else message.role,
                "prompt_details": message.prompt_details,
                "images": message.images,
                "user_query": message.user_query,
                "meta_data": message.meta_data if hasattr(message, "meta_data") else {},
                "created_at": message.created_at,
                "updated_at": message.updated_at,
            }
            return ThreadMessageSchema.model_validate(message_dict)
        return None

    async def get_messages_by_thread(
        self,
        thread_id: UUID,
        limit: Optional[int] = None
    ) -> List[ThreadMessageSchema]:
        """
        Get all messages for a thread.

        Args:
            thread_id: Unique identifier of the thread
            limit: Maximum number of messages to return

        Returns:
            List of ThreadMessageSchema
        """
        query = (
            select(SynapseThreadMessage)
            .where(SynapseThreadMessage.thread_uuid == thread_id)
            .order_by(SynapseThreadMessage.created_at)
        )

        if limit:
            query = query.limit(limit)

        result = await self._execute_query(query)
        messages = result.scalars().all()

        return [
            ThreadMessageSchema.model_validate({
                "id": msg.id,
                "thread_uuid": msg.thread_uuid,
                "parent_message_id": msg.parent_message_id,
                "content": msg.content,
                "role": msg.role.value if hasattr(msg.role, 'value') else msg.role,
                "prompt_details": msg.prompt_details,
                "images": msg.images,
                "user_query": msg.user_query,
                "meta_data": msg.meta_data if hasattr(msg, "meta_data") else {},
                "created_at": msg.created_at,
                "updated_at": msg.updated_at,
            })
            for msg in messages
        ]


class TaskDAO(BaseDAO):
    """
    Data Access Object for SynapseTask operations.
    """

    def __init__(self, session):
        super().__init__(session, SynapseTask)

    async def get_pending_task_for_thread(self, thread_id: UUID) -> Optional[SynapseTask]:
        """
        Get the pending task for a thread.

        Args:
            thread_id: Unique identifier of the thread

        Returns:
            SynapseTask if found, None otherwise
        """
        query = select(SynapseTask).where(
            SynapseTask.thread_id == thread_id,
            SynapseTask.status == SynapseTaskStatus.PENDING.value
        )
        result = await self._execute_query(query)
        return result.scalar_one_or_none()

    async def create_task(self, thread_id: UUID, task_id: UUID) -> SynapseTask:
        """
        Create a new task for a thread.

        Args:
            thread_id: Unique identifier of the thread
            task_id: Unique identifier for the task

        Returns:
            Created SynapseTask
        """
        task = self.add_object({
            "id": task_id,
            "thread_id": thread_id,
            "status": SynapseTaskStatus.PENDING.value,
        })
        await self._commit()
        return task

    async def update_task_status(self, task_id: UUID, status: SynapseTaskStatus) -> bool:
        """
        Update task status.

        Args:
            task_id: Unique identifier of the task
            status: New status

        Returns:
            True if updated, False if not found
        """
        update_query = (
            update(SynapseTask)
            .where(SynapseTask.id == task_id)
            .values(status=status.value)
        )
        result = await self._execute_query(update_query)
        await self._commit()
        return result.rowcount > 0
