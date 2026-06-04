"""
Pydantic schemas for Synapse Chat module.

Provides request/response schemas for thread and message operations.
"""

from typing import Any, Dict, List, Optional, Union
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from synapse.chat.models import AgentType, MessageRole, TaskStatus


class CreateThreadRequest(BaseModel):
    """
    Request schema for creating a new thread.

    Supports both integer and string IDs:
    - user_id / org_id: Can be int or str, auto-mapped to appropriate column
    - user_id_str / org_id_str: Explicit string IDs
    """
    title: Optional[str] = None
    product: str
    # Flexible ID fields - accepts both int and str
    user_id: Optional[Union[int, str]] = None
    org_id: Optional[Union[int, str]] = None
    # Explicit string ID fields
    user_id_str: Optional[str] = None
    org_id_str: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None
    agent_type: Optional[str] = Field(
        None,
        description="Agent type for the thread (analytics or conversational)"
    )
    user_email: Optional[str] = None


class CreateMessageRequest(BaseModel):
    """Request schema for creating a new message."""
    role: str
    content: Any
    product: str
    thread_uuid: Optional[UUID] = None
    parent_message_id: Optional[UUID] = None
    requested_by: Optional[str] = None
    prompt_details: Optional[Dict[str, Any]] = None
    agent_type: Optional[str] = None
    images: Optional[List[Any]] = None
    user_query: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = {}


class ThreadSchema(BaseModel):
    """Response schema for thread data."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: Optional[str] = None
    product: str
    # Integer IDs
    user_id: Optional[int] = None
    org_id: Optional[int] = None
    # String IDs
    user_id_str: Optional[str] = None
    org_id_str: Optional[str] = None
    created_at: int
    updated_at: int
    last_message_id: Optional[UUID] = None
    meta: Optional[Dict[str, Any]] = None
    agent_type: Optional[str] = None
    task_status: Optional[str] = None


class ThreadMessageSchema(BaseModel):
    """Response schema for thread message data."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    thread_uuid: Optional[UUID] = None
    parent_message_id: Optional[UUID] = None
    content: Optional[Any] = None
    role: str
    prompt_details: Optional[Dict[str, Any]] = None
    images: Optional[List[Any]] = None
    user_query: Optional[str] = None
    meta_data: Optional[Dict[str, Any]] = {}
    created_at: Optional[int] = None
    updated_at: Optional[int] = None


class ThreadQueryParams(BaseModel):
    """Query parameters for listing threads."""
    product: str = Field(..., description="The product to filter threads")
    page: int = Field(default=1, ge=1, description="Page number for pagination")
    page_size: int = Field(10, ge=1, le=100, description="Number of items per page")
    query: Optional[str] = Field(None, description="Search query for thread messages")
    agent_type: Optional[str] = None


class UpdateThreadRequest(BaseModel):
    """Request schema for updating a thread."""
    title: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None
    agent_type: Optional[str] = None
    last_message_id: Optional[UUID] = None


class PaginationInfo(BaseModel):
    """Pagination information for list responses."""
    current_page: int
    page_size: int
    has_next: bool
    has_prev: bool = False
    total_count: Optional[int] = None
    total_pages: Optional[int] = None


class ThreadListResponse(BaseModel):
    """Response schema for listing threads with pagination."""
    threads: List[ThreadSchema]
    pagination: PaginationInfo


class ConversationMessage(BaseModel):
    """Processed message for conversation context."""
    id: UUID
    role: str
    content: Any
    parent_message_id: Optional[UUID] = None
    created_at: Optional[int] = None


# ============================================================================
# Thread Messages Response Schemas (matching target API format)
# ============================================================================


class MessageContentBlock(BaseModel):
    """
    A content block within a message.

    Supports various types: text, prompt_enhanced, toolStart, toolUsed,
    agentUsed, streaming, chart, link, next_questions, consolidated_data, etc.
    """
    type: Optional[str] = None
    content: Optional[Any] = None
    tip: Optional[str] = None
    name: Optional[str] = None
    detail: Optional[Dict[str, Any]] = None
    run_id: Optional[str] = None
    call_id: Optional[str] = None
    message: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(extra="allow")


class MessageReaction(BaseModel):
    """
    Reaction information for a message (likes/dislikes).
    """
    type: Optional[str] = None
    dislike_reason_id: Optional[str] = None
    details: Optional[str] = None


class MessageMetadata(BaseModel):
    """
    Metadata associated with a message.
    """
    agent_type: Optional[str] = None
    selected_kbs: Optional[List[str]] = Field(default_factory=list)
    response_format: Optional[str] = ""
    response_length: Optional[int] = None

    model_config = ConfigDict(extra="allow")


class ThreadMessageResponse(BaseModel):
    """
    Response schema for a thread message in the thread_messages format.

    This matches the target API format with:
    - uuid instead of id
    - content as array of content blocks
    - reaction object
    - metadata object
    """
    uuid: UUID
    role: str
    content: List[MessageContentBlock] = Field(default_factory=list)
    thread_uuid: UUID
    parent_message_id: Optional[UUID] = None
    prompt_details: Optional[Dict[str, Any]] = Field(default_factory=dict)
    images: Optional[List[Any]] = Field(default_factory=list)
    reaction: MessageReaction = Field(default_factory=MessageReaction)
    metadata: MessageMetadata = Field(default_factory=MessageMetadata)

    model_config = ConfigDict(from_attributes=True)


class ThreadMessagesData(BaseModel):
    """
    Data payload for get thread messages response.
    """
    thread_messages: List[ThreadMessageResponse]
    active_task: bool = False


class GetThreadMessagesResponse(BaseModel):
    """
    Complete response schema for getting thread messages.

    Matches the target API format:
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
    identifier: str
    success: bool = True
    message: Optional[str] = None
    errors: Optional[Any] = None
    data: ThreadMessagesData
    code: int = 200


# ============================================================================
# Thread List Response Schemas (matching target API format)
# ============================================================================


class ThreadItemResponse(BaseModel):
    """
    Response schema for a single thread in the threads list.

    Matches the target API format with:
    - id as string (UUID)
    - user_id and org_id as strings
    - is_running flag
    """
    id: str
    title: Optional[str] = None
    product: str
    user_id: Optional[str] = None
    org_id: Optional[str] = None
    created_at: int
    updated_at: int
    last_message_id: Optional[str] = None
    meta: Optional[Dict[str, Any]] = Field(default_factory=dict)
    agent_type: Optional[str] = None
    task_status: Optional[str] = None
    is_running: bool = False

    model_config = ConfigDict(from_attributes=True)


class ThreadListPagination(BaseModel):
    """Pagination info for thread list response."""
    current_page: int
    page_size: int
    has_next: bool


class ThreadListData(BaseModel):
    """Data payload for threads list response."""
    threads: List[ThreadItemResponse]
    pagination: ThreadListPagination


class GetThreadsResponse(BaseModel):
    """
    Complete response schema for listing threads.

    Matches the target API format:
    {
        "identifier": "...",
        "success": true,
        "message": null,
        "errors": null,
        "data": {
            "threads": [...],
            "pagination": {...}
        },
        "code": 200
    }
    """
    identifier: str
    success: bool = True
    message: Optional[str] = None
    errors: Optional[Any] = None
    data: ThreadListData
    code: int = 200
