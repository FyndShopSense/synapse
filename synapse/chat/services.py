"""
Service layer for Synapse Chat module.

Provides high-level operations for thread and message management.
"""

import uuid
from typing import Any, Dict, List, Optional, Tuple

import uuid6

from synapse.core.database import ConnectionHandler
from synapse.core.logging import get_logger
from synapse.chat.dao import ThreadDAO, ThreadMessageDAO, TaskDAO
from synapse.chat.models import (
    SynapseThread,
    SynapseThreadMessage,
    SynapseAgentType,
    SynapseMessageRole,
)
from synapse.chat.schemas import (
    CreateThreadRequest,
    CreateMessageRequest,
    ThreadSchema,
    ThreadMessageSchema,
    ThreadQueryParams,
    UpdateThreadRequest,
    GetThreadMessagesResponse,
    ThreadMessagesData,
    ThreadMessageResponse,
    MessageContentBlock,
    MessageReaction,
    MessageMetadata,
    GetThreadsResponse,
    ThreadListData,
    ThreadListPagination,
    ThreadItemResponse,
)
from synapse.chat.exceptions import (
    ThreadNotFoundError,
    ThreadCreationError,
    ThreadMessageCreationError,
    ThreadUpdateError,
    ThreadDeletionError,
    ThreadAccessError,
    ThreadInProgressError,
    ConversationTreeError,
)
from synapse.chat.conversation_tree import ConversationTree

logger = get_logger(__name__)


class ThreadService:
    """
    Service class for managing thread-related operations.

    Provides methods for creating, updating, and managing threads and messages.
    """

    def __init__(self, connection_handler: ConnectionHandler):
        """
        Initialize ThreadService.

        Args:
            connection_handler: Handler for database connections
        """
        self.connection_handler = connection_handler
        self.thread_dao = ThreadDAO(session=connection_handler.session)
        self.thread_message_dao = ThreadMessageDAO(session=connection_handler.session)
        self.task_dao = TaskDAO(session=connection_handler.session)

    def _parse_user_org_ids(
        self,
        user_id: Optional[Any],
        org_id: Optional[Any],
        user_id_str: Optional[str] = None,
        org_id_str: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Parse user and org IDs into appropriate int/str columns.

        Args:
            user_id: User ID (can be int or str)
            org_id: Org ID (can be int or str)
            user_id_str: Explicit string user ID
            org_id_str: Explicit string org ID

        Returns:
            Dict with user_id, user_id_str, org_id, org_id_str
        """
        result = {
            "user_id": None,
            "user_id_str": user_id_str,
            "org_id": None,
            "org_id_str": org_id_str,
        }

        # Handle user_id
        if user_id is not None:
            if isinstance(user_id, int):
                result["user_id"] = user_id
            elif isinstance(user_id, str):
                # Try to parse as int, otherwise use as string
                try:
                    result["user_id"] = int(user_id)
                except ValueError:
                    result["user_id_str"] = user_id

        # Handle org_id
        if org_id is not None:
            if isinstance(org_id, int):
                result["org_id"] = org_id
            elif isinstance(org_id, str):
                # Try to parse as int, otherwise use as string
                try:
                    result["org_id"] = int(org_id)
                except ValueError:
                    result["org_id_str"] = org_id

        return result

    async def create_thread(
        self,
        create_thread_request: CreateThreadRequest
    ) -> ThreadSchema:
        """
        Create a new thread.

        Args:
            create_thread_request: Request containing thread details

        Returns:
            Created thread schema

        Raises:
            ThreadCreationError: If creation fails
        """
        try:
            logger.info(
                "Creating new thread",
                title=create_thread_request.title,
                user_id=create_thread_request.user_id,
                product=create_thread_request.product,
            )

            # Parse user and org IDs
            id_fields = self._parse_user_org_ids(
                user_id=create_thread_request.user_id,
                org_id=create_thread_request.org_id,
                user_id_str=create_thread_request.user_id_str,
                org_id_str=create_thread_request.org_id_str,
            )

            thread_data = {
                "id": uuid6.uuid7(),
                "title": create_thread_request.title or "New Chat",
                "product": create_thread_request.product,
                "meta": create_thread_request.meta or {},
                "user_email": create_thread_request.user_email,
                **id_fields,
            }

            if create_thread_request.agent_type:
                thread_data["agent_type"] = SynapseAgentType(
                    create_thread_request.agent_type.lower()
                )

            thread = self.thread_dao.add_object(thread_data)
            await self.connection_handler.commit()

            logger.info("Thread created successfully", thread_id=str(thread.id))
            return ThreadSchema.model_validate(thread)

        except Exception as e:
            logger.error("Failed to create thread", error=str(e))
            raise ThreadCreationError(str(e))

    async def update_thread(
        self,
        thread_id: uuid.UUID,
        update_request: UpdateThreadRequest
    ) -> ThreadSchema:
        """
        Update an existing thread.

        Args:
            thread_id: Unique identifier of the thread
            update_request: Request containing update values

        Returns:
            Updated thread schema

        Raises:
            ThreadNotFoundError: If thread not found
            ThreadUpdateError: If update fails
        """
        try:
            logger.info("Updating thread", thread_id=str(thread_id))

            update_values = {}
            for attr, value in vars(update_request).items():
                if value is not None:
                    update_values[attr] = value

            await self.thread_dao.update_thread(
                thread_uuid=thread_id,
                update_values_dict=update_values
            )

            updated_thread = await self.thread_dao.get_thread_by_id(thread_id)
            if not updated_thread:
                raise ThreadNotFoundError(str(thread_id))

            logger.info("Thread updated successfully", thread_id=str(thread_id))
            return updated_thread

        except ThreadNotFoundError:
            raise
        except Exception as e:
            logger.error(
                "Failed to update thread",
                thread_id=str(thread_id),
                error=str(e)
            )
            raise ThreadUpdateError(str(thread_id), str(e))

    async def create_thread_message(
        self,
        create_message_request: CreateMessageRequest,
        user_id: Optional[str] = None,
        org_id: Optional[str] = None,
        email: Optional[str] = None,
    ) -> ThreadMessageSchema:
        """
        Create a new message in a thread.

        If no thread is specified, creates a new thread first.

        Args:
            create_message_request: Request containing message details
            user_id: User ID for the message creator
            org_id: Organization ID
            email: User email

        Returns:
            Created message schema

        Raises:
            ThreadMessageCreationError: If creation fails
        """
        try:
            logger.info(
                "Creating thread message",
                thread_id=(
                    str(create_message_request.thread_uuid)
                    if create_message_request.thread_uuid
                    else None
                ),
                user_id=user_id,
                role=create_message_request.role,
            )

            if create_message_request.thread_uuid is None:
                thread_meta = {}
                if (
                    create_message_request.metadata
                    and "agent_type" in create_message_request.metadata
                ):
                    thread_meta["agent_type"] = create_message_request.metadata["agent_type"]

                content_title = "New Chat"
                if create_message_request.content:
                    if isinstance(create_message_request.content, list):
                        if create_message_request.content and isinstance(create_message_request.content[0], dict):
                            content_title = create_message_request.content[0].get("content", "New Chat")
                    elif isinstance(create_message_request.content, str):
                        content_title = create_message_request.content[:50]

                thread = await self.create_thread(
                    create_thread_request=CreateThreadRequest(
                        title=content_title,
                        product=create_message_request.product,
                        meta=thread_meta,
                        user_id=user_id,
                        org_id=org_id,
                        agent_type=create_message_request.agent_type,
                        user_email=email,
                    )
                )
                create_message_request.thread_uuid = thread.id
                logger.info("Created new thread for message", thread_id=str(thread.id))

            message_role = SynapseMessageRole(create_message_request.role.lower())

            thread_message = self.thread_message_dao.add_object({
                "id": uuid6.uuid7(),
                "content": create_message_request.content,
                "role": message_role,
                "thread_uuid": create_message_request.thread_uuid,
                "parent_message_id": create_message_request.parent_message_id,
                "prompt_details": create_message_request.prompt_details or {},
                "images": create_message_request.images,
                "user_query": create_message_request.user_query,
                "meta_data": create_message_request.metadata,
            })

            await self.connection_handler.commit()

            logger.info(
                "Thread message created successfully",
                message_id=str(thread_message.id),
                thread_id=str(create_message_request.thread_uuid),
            )

            return ThreadMessageSchema.model_validate({
                "id": thread_message.id,
                "thread_uuid": thread_message.thread_uuid,
                "parent_message_id": thread_message.parent_message_id,
                "content": thread_message.content,
                "role": thread_message.role.value,
                "prompt_details": thread_message.prompt_details,
                "images": thread_message.images,
                "user_query": thread_message.user_query,
                "meta_data": thread_message.meta_data,
                "created_at": thread_message.created_at,
                "updated_at": thread_message.updated_at,
            })

        except Exception as e:
            await self.connection_handler.rollback()
            logger.error("Failed to create thread message", error=str(e))
            raise ThreadMessageCreationError(str(e))

    async def get_thread(self, thread_id: uuid.UUID) -> Optional[ThreadSchema]:
        """
        Get a thread by ID.

        Args:
            thread_id: Unique identifier of the thread

        Returns:
            Thread schema if found, None otherwise
        """
        return await self.thread_dao.get_thread_by_id(thread_id)

    async def get_threads_with_pagination(
        self,
        user_id: str,
        query_params: ThreadQueryParams,
        org_id: Optional[str] = None,
    ) -> dict:
        """
        Retrieve threads with pagination.

        Args:
            user_id: User ID to filter by
            query_params: Pagination and filter parameters
            org_id: Organization ID to filter by

        Returns:
            Dictionary with threads and pagination info
        """
        try:
            logger.info(
                "Fetching threads with pagination",
                user_id=user_id,
                org_id=org_id,
                page=query_params.page,
                page_size=query_params.page_size,
                product=query_params.product,
            )

            threads = await self.thread_dao.get_threads_with_pagination(
                user_id,
                query_params.product,
                query_params.page,
                query_params.page_size,
                query_params.query,
                org_id,
                query_params.agent_type,
            )

            logger.info(
                "Threads fetched successfully",
                user_id=user_id,
                thread_count=len(threads.get("threads", [])),
            )
            return threads

        except Exception as e:
            logger.error("Failed to fetch threads", user_id=user_id, error=str(e))
            raise

    async def get_threads_response(
        self,
        user_id: str,
        query_params: ThreadQueryParams,
        org_id: Optional[str] = None,
        request_identifier: Optional[str] = None,
    ) -> GetThreadsResponse:
        """
        Retrieve threads with pagination in the target API format.

        Returns threads formatted with:
        - id, user_id, org_id as strings
        - is_running flag (based on task_status)
        - Wrapped in standard response envelope

        Args:
            user_id: User ID to filter by
            query_params: Pagination and filter parameters
            org_id: Organization ID to filter by
            request_identifier: Optional identifier for the response

        Returns:
            GetThreadsResponse matching target API format
        """
        try:
            logger.info(
                "Fetching threads response",
                user_id=user_id,
                org_id=org_id,
                page=query_params.page,
                page_size=query_params.page_size,
                product=query_params.product,
            )

            result = await self.thread_dao.get_threads_with_pagination(
                user_id,
                query_params.product,
                query_params.page,
                query_params.page_size,
                query_params.query,
                org_id,
                query_params.agent_type,
            )

            threads_data = result.get("threads", [])
            pagination_data = result.get("pagination", {})

            formatted_threads = []
            for thread in threads_data:
                task_status = thread.get("task_status")
                is_running = task_status == "pending" if task_status else False

                formatted_thread = ThreadItemResponse(
                    id=str(thread.get("id", "")),
                    title=thread.get("title"),
                    product=thread.get("product", ""),
                    user_id=str(thread.get("user_id", "")) if thread.get("user_id") else thread.get("user_id_str"),
                    org_id=str(thread.get("org_id", "")) if thread.get("org_id") else thread.get("org_id_str"),
                    created_at=thread.get("created_at", 0),
                    updated_at=thread.get("updated_at", 0),
                    last_message_id=str(thread.get("last_message_id", "")) if thread.get("last_message_id") else None,
                    meta=thread.get("meta") or {},
                    agent_type=thread.get("agent_type"),
                    task_status=task_status,
                    is_running=is_running,
                )
                formatted_threads.append(formatted_thread)

            identifier = request_identifier or str(uuid.uuid4())

            logger.info(
                "Threads response created",
                user_id=user_id,
                thread_count=len(formatted_threads),
            )

            return GetThreadsResponse(
                identifier=identifier,
                success=True,
                message=None,
                errors=None,
                data=ThreadListData(
                    threads=formatted_threads,
                    pagination=ThreadListPagination(
                        current_page=pagination_data.get("current_page", query_params.page),
                        page_size=pagination_data.get("page_size", query_params.page_size),
                        has_next=pagination_data.get("has_next", False),
                    ),
                ),
                code=200,
            )

        except Exception as e:
            logger.error("Failed to fetch threads response", user_id=user_id, error=str(e))
            raise

    async def get_thread_messages(
        self,
        thread_id: uuid.UUID,
        last_message_id: Optional[uuid.UUID] = None,
    ) -> List[Dict[str, Any]]:
        """
        Retrieve thread messages as a conversation path.

        Uses conversation tree to get messages from root to specified message.

        Args:
            thread_id: Unique identifier of the thread
            last_message_id: Optional message ID to trace path to

        Returns:
            List of processed conversation messages

        Raises:
            ThreadNotFoundError: If thread not found
            ConversationTreeError: If tree processing fails
        """
        try:
            logger.info(
                "Processing current thread messages",
                thread_id=str(thread_id),
                last_message_id=str(last_message_id) if last_message_id else None,
            )

            thread = await self.thread_dao.get_thread_by_id(thread_id)
            if not thread:
                raise ThreadNotFoundError(str(thread_id))

            thread_messages = await self.thread_dao.get_thread_messages(thread_id)

            message_id_to_start_from = last_message_id or thread.last_message_id

            conversation_tree = ConversationTree()
            conversation_tree.current_conv_thread_id = thread_id

            conversation_tree.build_tree(thread_messages)

            if message_id_to_start_from:
                path_to_message = conversation_tree.find_path_to_node(
                    message_id_to_start_from
                )
                if path_to_message:
                    conversation_tree.process_conversation_message(path_to_message)
            elif thread_messages:
                leaves = conversation_tree.get_all_leaf_nodes()
                if leaves:
                    latest_leaf = max(
                        leaves,
                        key=lambda node: (
                            node.message.created_at
                            if hasattr(node.message, "created_at")
                            else node.message.get("created_at")
                        ),
                    )
                    path_to_message = conversation_tree.find_path_to_node(
                        latest_leaf.id
                    )
                    if path_to_message:
                        conversation_tree.process_conversation_message(path_to_message)

            logger.info(
                "Thread messages processed successfully",
                thread_id=str(thread_id),
                processed_messages=len(conversation_tree.conv_messages),
            )
            return conversation_tree.conv_messages

        except ThreadNotFoundError:
            raise
        except Exception as e:
            logger.error(
                "Failed to process conversation tree",
                thread_id=str(thread_id),
                error=str(e),
            )
            raise ConversationTreeError(str(e))

    async def delete_thread(
        self,
        thread_id: uuid.UUID,
        user_id: Optional[str] = None
    ) -> None:
        """
        Delete a thread and all associated messages.

        Args:
            thread_id: Unique identifier of the thread
            user_id: Optional user ID for access control

        Raises:
            ThreadNotFoundError: If thread not found
            ThreadInProgressError: If thread has active tasks
            ThreadDeletionError: If deletion fails
        """
        try:
            logger.info("Deleting thread", thread_id=str(thread_id))

            thread = await self.thread_dao.get_thread_by_id(thread_id)
            if not thread:
                raise ThreadNotFoundError(str(thread_id))

            if user_id and thread.user_id != user_id:
                raise ThreadAccessError("User does not own this thread")

            active_task = await self.task_dao.get_pending_task_for_thread(thread_id)
            if active_task:
                raise ThreadInProgressError(str(thread_id))

            await self.thread_dao.delete_thread(thread_id)

            logger.info("Thread deleted successfully", thread_id=str(thread_id))

        except (ThreadNotFoundError, ThreadAccessError, ThreadInProgressError):
            raise
        except Exception as e:
            logger.error(
                "Failed to delete thread",
                thread_id=str(thread_id),
                error=str(e)
            )
            raise ThreadDeletionError(str(thread_id), str(e))

    async def get_active_task_for_thread(
        self,
        thread_id: uuid.UUID
    ) -> Optional[Any]:
        """
        Get the active task for a thread.

        Args:
            thread_id: Unique identifier of the thread

        Returns:
            Active task if exists, None otherwise
        """
        return await self.task_dao.get_pending_task_for_thread(thread_id)

    async def create_task(
        self,
        thread_id: uuid.UUID,
        task_id: uuid.UUID,
    ) -> Any:
        """
        Create a new task for a thread.

        Args:
            thread_id: Unique identifier of the thread
            task_id: Unique identifier for the task

        Returns:
            Created task
        """
        return await self.task_dao.create_task(thread_id, task_id)

    async def update_task_status(
        self,
        task_id: uuid.UUID,
        status: str,
    ) -> bool:
        """
        Update task status.

        Args:
            task_id: Unique identifier of the task
            status: New status value

        Returns:
            True if updated, False if not found
        """
        from synapse.chat.models import SynapseTaskStatus
        return await self.task_dao.update_task_status(
            task_id, SynapseTaskStatus(status)
        )

    async def update_last_message_id(
        self,
        thread_id: uuid.UUID,
        message_id: uuid.UUID
    ) -> None:
        """
        Update the last message ID for a thread.

        Args:
            thread_id: Unique identifier of the thread
            message_id: ID of the latest message
        """
        await self.thread_dao.update_thread(
            thread_uuid=thread_id,
            update_values_dict={"last_message_id": message_id}
        )
        await self.connection_handler.commit()

    async def get_thread_messages_response(
        self,
        thread_id: uuid.UUID,
        last_message_id: Optional[uuid.UUID] = None,
        request_identifier: Optional[str] = None,
    ) -> GetThreadMessagesResponse:
        """
        Get thread messages formatted as the target API response.

        Returns messages with:
        - uuid (instead of id)
        - content as array of content blocks
        - reaction object
        - metadata object
        - active_task status

        Args:
            thread_id: Unique identifier of the thread
            last_message_id: Optional message ID to trace path to
            request_identifier: Optional identifier for the response

        Returns:
            GetThreadMessagesResponse with thread_messages and active_task

        Raises:
            ThreadNotFoundError: If thread not found
        """
        try:
            logger.info(
                "Getting thread messages response",
                thread_id=str(thread_id),
                last_message_id=str(last_message_id) if last_message_id else None,
            )

            thread = await self.thread_dao.get_thread_by_id(thread_id)
            if not thread:
                raise ThreadNotFoundError(str(thread_id))

            thread_messages = await self.thread_dao.get_thread_messages(thread_id)

            active_task = await self.task_dao.get_pending_task_for_thread(thread_id)
            has_active_task = active_task is not None

            formatted_messages = []
            for msg in thread_messages:
                formatted_msg = self._format_message_response(msg, thread)
                formatted_messages.append(formatted_msg)

            identifier = request_identifier or str(uuid.uuid4())

            logger.info(
                "Thread messages response created",
                thread_id=str(thread_id),
                message_count=len(formatted_messages),
                active_task=has_active_task,
            )

            return GetThreadMessagesResponse(
                identifier=identifier,
                success=True,
                message=None,
                errors=None,
                data=ThreadMessagesData(
                    thread_messages=formatted_messages,
                    active_task=has_active_task,
                ),
                code=200,
            )

        except ThreadNotFoundError:
            raise
        except Exception as e:
            logger.error(
                "Failed to get thread messages response",
                thread_id=str(thread_id),
                error=str(e),
            )
            raise

    def _format_message_response(
        self,
        message: ThreadMessageSchema,
        thread: ThreadSchema,
    ) -> ThreadMessageResponse:
        """
        Format a message into the ThreadMessageResponse format.

        Args:
            message: The message to format
            thread: The thread the message belongs to

        Returns:
            ThreadMessageResponse with proper content blocks and metadata
        """
        content_blocks = self._parse_content_to_blocks(message.content, message.role)

        meta_data = message.meta_data or {}
        metadata = MessageMetadata(
            agent_type=meta_data.get("agent_type") or (
                thread.agent_type if thread.agent_type else None
            ),
            selected_kbs=meta_data.get("selected_kbs", []),
            response_format=meta_data.get("response_format", ""),
            response_length=meta_data.get("response_length"),
        )

        reaction = MessageReaction(
            type=meta_data.get("reaction_type"),
            dislike_reason_id=meta_data.get("dislike_reason_id"),
            details=meta_data.get("reaction_details"),
        )

        return ThreadMessageResponse(
            uuid=message.id,
            role=message.role,
            content=content_blocks,
            thread_uuid=message.thread_uuid,
            parent_message_id=message.parent_message_id,
            prompt_details=message.prompt_details or {},
            images=message.images or [],
            reaction=reaction,
            metadata=metadata,
        )

    def _parse_content_to_blocks(
        self,
        content: Any,
        role: str,
    ) -> List[MessageContentBlock]:
        """
        Parse message content into content blocks.

        Handles various content formats:
        - String: converts to single text block
        - List of dicts: converts each dict to a content block
        - Dict with 'content' key: extracts content
        - None: returns empty list

        Args:
            content: The raw content to parse
            role: The role of the message (user/assistant/etc)

        Returns:
            List of MessageContentBlock
        """
        if content is None:
            return []

        if isinstance(content, str):
            return [MessageContentBlock(content=content)]

        if isinstance(content, list):
            blocks = []
            for item in content:
                if isinstance(item, dict):
                    block = MessageContentBlock(**item)
                    blocks.append(block)
                elif isinstance(item, str):
                    blocks.append(MessageContentBlock(content=item))
                else:
                    blocks.append(MessageContentBlock(content=str(item)))
            return blocks

        if isinstance(content, dict):
            if "content" in content and isinstance(content["content"], str):
                return [MessageContentBlock(content=content["content"])]

            if "text" in content:
                blocks = [MessageContentBlock(
                    type="text",
                    content=content["text"]
                )]
                if "tool_calls" in content:
                    for tc in content.get("tool_calls", []):
                        blocks.append(MessageContentBlock(
                            type="tool_call",
                            name=tc.get("name"),
                            detail=tc,
                        ))
                return blocks

            return [MessageContentBlock(**content)]

        return [MessageContentBlock(content=str(content))]
