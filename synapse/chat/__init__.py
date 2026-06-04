"""
Synapse Chat Module

Provides thread and message management for chat services.
All models are prefixed with 'Synapse' to avoid naming conflicts.
"""

from synapse.chat.models import (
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
)
from synapse.chat.schemas import (
    CreateThreadRequest,
    CreateMessageRequest,
    ThreadSchema,
    ThreadMessageSchema,
    ThreadQueryParams,
    # Thread Messages Response schemas
    GetThreadMessagesResponse,
    ThreadMessagesData,
    ThreadMessageResponse,
    MessageContentBlock,
    MessageReaction,
    MessageMetadata,
    # Threads List Response schemas
    GetThreadsResponse,
    ThreadListData,
    ThreadListPagination,
    ThreadItemResponse,
)
from synapse.chat.exceptions import (
    ThreadNotFoundError,
    ThreadCreationError,
    ThreadUpdateError,
    ThreadDeletionError,
    ThreadMessageNotFoundError,
    ThreadMessageCreationError,
    ThreadAccessError,
    ThreadInProgressError,
    ConversationTreeError,
)
from synapse.chat.dao import ThreadDAO, ThreadMessageDAO, TaskDAO
from synapse.chat.services import ThreadService
from synapse.chat.conversation_tree import ConversationTree

__all__ = [
    # Prefixed Models (recommended)
    "SynapseThread",
    "SynapseThreadMessage",
    "SynapseTask",
    "SynapseAgentType",
    "SynapseMessageRole",
    "SynapseTaskStatus",
    # Aliases (backward compatibility)
    "Thread",
    "ThreadMessage",
    "Task",
    "AgentType",
    "MessageRole",
    "TaskStatus",
    # Schemas
    "CreateThreadRequest",
    "CreateMessageRequest",
    "ThreadSchema",
    "ThreadMessageSchema",
    "ThreadQueryParams",
    # Thread Messages Response schemas
    "GetThreadMessagesResponse",
    "ThreadMessagesData",
    "ThreadMessageResponse",
    "MessageContentBlock",
    "MessageReaction",
    "MessageMetadata",
    # Threads List Response schemas
    "GetThreadsResponse",
    "ThreadListData",
    "ThreadListPagination",
    "ThreadItemResponse",
    # Exceptions
    "ThreadNotFoundError",
    "ThreadCreationError",
    "ThreadUpdateError",
    "ThreadDeletionError",
    "ThreadMessageNotFoundError",
    "ThreadMessageCreationError",
    "ThreadAccessError",
    "ThreadInProgressError",
    "ConversationTreeError",
    # DAOs
    "ThreadDAO",
    "ThreadMessageDAO",
    "TaskDAO",
    # Services
    "ThreadService",
    # Utilities
    "ConversationTree",
]
