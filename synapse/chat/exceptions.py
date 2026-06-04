"""
Custom exceptions for Synapse Chat module.
"""


class SynapseError(Exception):
    """Base exception for Synapse library."""
    pass


class ThreadError(SynapseError):
    """Base exception for thread-related errors."""
    pass


class ThreadNotFoundError(ThreadError):
    """Raised when a thread is not found."""

    def __init__(self, thread_id: str):
        self.thread_id = thread_id
        super().__init__(f"Thread not found: {thread_id}")


class ThreadCreationError(ThreadError):
    """Raised when thread creation fails."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"Failed to create thread: {reason}")


class ThreadUpdateError(ThreadError):
    """Raised when thread update fails."""

    def __init__(self, thread_id: str, reason: str):
        self.thread_id = thread_id
        self.reason = reason
        super().__init__(f"Failed to update thread {thread_id}: {reason}")


class ThreadDeletionError(ThreadError):
    """Raised when thread deletion fails."""

    def __init__(self, thread_id: str, reason: str):
        self.thread_id = thread_id
        self.reason = reason
        super().__init__(f"Failed to delete thread {thread_id}: {reason}")


class ThreadAccessError(ThreadError):
    """Raised when user doesn't have access to a thread."""

    def __init__(self, message: str = "Access denied to thread"):
        super().__init__(message)


class ThreadInProgressError(ThreadError):
    """Raised when operation cannot proceed because thread has active tasks."""

    def __init__(self, thread_id: str):
        self.thread_id = thread_id
        super().__init__(f"Thread {thread_id} has active tasks in progress")


class ThreadMessageError(SynapseError):
    """Base exception for message-related errors."""
    pass


class ThreadMessageNotFoundError(ThreadMessageError):
    """Raised when a thread message is not found."""

    def __init__(self, message_id: str):
        self.message_id = message_id
        super().__init__(f"Thread message not found: {message_id}")


class ThreadMessageCreationError(ThreadMessageError):
    """Raised when message creation fails."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"Failed to create message: {reason}")


class ConversationTreeError(SynapseError):
    """Raised when conversation tree processing fails."""

    def __init__(self, reason: str):
        self.reason = reason
        super().__init__(f"Conversation tree error: {reason}")


class TaskError(SynapseError):
    """Base exception for task-related errors."""
    pass


class TaskNotFoundError(TaskError):
    """Raised when a task is not found."""

    def __init__(self, task_id: str):
        self.task_id = task_id
        super().__init__(f"Task not found: {task_id}")
