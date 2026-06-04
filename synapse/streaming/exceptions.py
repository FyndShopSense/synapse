"""
Exceptions for streaming service.
"""


class StreamingError(Exception):
    """Base exception for streaming errors."""
    pass


class StreamingConnectionError(StreamingError):
    """Error connecting to streaming infrastructure."""
    pass


class StreamingTimeoutError(StreamingError):
    """Timeout waiting for streaming data."""
    pass


class WorkflowExecutionError(StreamingError):
    """Error executing Temporal workflow."""
    pass


class RedisStreamError(StreamingError):
    """Error with Redis stream operations."""
    pass


class AgentExecutionError(StreamingError):
    """Error executing agent."""
    pass
