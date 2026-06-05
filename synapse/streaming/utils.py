"""
Utilities for streaming service.

Provides formatting and buffering helpers.
"""

import json
from typing import Any, Dict, List, Optional

from synapse.streaming.schemas import STREAM_TOKEN, StreamEvent, StreamEventType


def format_with_token(data: Dict[str, Any]) -> str:
    """
    Format data with the stream token prefix.

    Args:
        data: Dictionary to format

    Returns:
        Token-prefixed JSON string
    """
    return f"{STREAM_TOKEN}: {json.dumps(data)}"


def format_stream_event(
    event_type: StreamEventType,
    data: Optional[Dict[str, Any]] = None,
) -> str:
    """
    Format a stream event with token prefix.

    Args:
        event_type: Type of streaming event
        data: Event data dictionary

    Returns:
        Token-prefixed JSON string
    """
    event = StreamEvent(type=event_type, data=data or {})
    return event.to_sse()


def format_thread_created(thread_id: str) -> str:
    """Format thread created event."""
    return format_with_token({
        "type": "thread_created",
        "content": thread_id,
    })


def format_user_message_created(message_id: str) -> str:
    """Format user message created event."""
    return format_with_token({
        "type": "user_message_created",
        "content": message_id,
    })


def format_stream_start(agent_type: str) -> str:
    """Format stream start event."""
    return format_with_token({
        "type": "stream_start",
        "content": agent_type,
    })


def format_stream_chunk(content: str) -> str:
    """
    Format stream content chunk.

    If content is already JSON from agent (tool responses), pass through with token.
    Otherwise wrap as streaming content.
    """
    # Try to parse as JSON - if it's already formatted by agent, pass through
    try:
        parsed = json.loads(content)
        # Agent-formatted response - add token prefix only
        return f"{STREAM_TOKEN}: {content}"
    except (json.JSONDecodeError, TypeError):
        # Plain text content - wrap as streaming
        return format_with_token({
            "message": {},
            "name": "supervisor_agent",
            "type": "streaming",
            "content": content,
            "detail": {},
        })


def format_stream_end() -> str:
    """Format stream end event."""
    return format_with_token({
        "type": "stream_end",
    })


def format_tool_start(name: str, input_data: Dict[str, Any]) -> str:
    """Format tool start event."""
    return format_with_token({
        "type": "tool_start",
        "name": name,
        "input": input_data,
    })


def format_tool_used(name: str, output: Any) -> str:
    """Format tool used event."""
    return format_with_token({
        "type": "tool_used",
        "name": name,
        "output": output,
    })


def format_assistant_message_created(message_id: str) -> str:
    """Format assistant message created event."""
    return format_with_token({
        "type": "assistant_message_created",
        "content": message_id,
    })


def format_error(error: str, name: str = "UNKNOWN_ERROR", details: Dict[str, Any] = None) -> str:
    """Format error event with error name/code.

    Args:
        error: Error message
        name: Error code/name (e.g., "MODEL_NOT_FOUND")
        details: Additional error details
    """
    event = {
        "type": "error",
        "name": name,
        "content": error,
    }
    if details:
        event["details"] = details
    return format_with_token(event)


class MessageBuffer:
    """
    Buffer for accumulating streamed message content.

    Provides utilities for building up messages from chunks.
    """

    def __init__(self):
        """Initialize message buffer."""
        self._content: List[str] = []
        self._tool_calls: List[Dict[str, Any]] = []

    def append(self, content: str) -> None:
        """Append content to buffer."""
        self._content.append(content)

    def add_tool_call(self, tool_call: Dict[str, Any]) -> None:
        """Add a tool call to buffer."""
        self._tool_calls.append(tool_call)

    @property
    def content(self) -> str:
        """Get accumulated content."""
        return "".join(self._content)

    @property
    def tool_calls(self) -> List[Dict[str, Any]]:
        """Get tool calls."""
        return self._tool_calls.copy()

    def clear(self) -> None:
        """Clear buffer."""
        self._content.clear()
        self._tool_calls.clear()

    def is_empty(self) -> bool:
        """Check if buffer is empty."""
        return len(self._content) == 0 and len(self._tool_calls) == 0


class AssistantMessageBuffer:
    """
    Buffer for accumulating assistant message content as structured blocks.

    Processes streaming events and accumulates them into structured content
    blocks that match the target API response format. Groups consecutive
    streaming chunks together and extracts consolidated links from tool outputs.

    This is used to build the assistant message content that gets saved to DB,
    ensuring the content field contains an array of typed content blocks.

    Example output from get_json_content():
        [
            {"type": "prompt_enhanced", "content": "..."},
            {"type": "toolStart", "name": "get_instructions_tool", ...},
            {"type": "toolUsed", "name": "get_instructions_tool", ...},
            {"type": "streaming", "content": "Combined streaming text..."},
            {"type": "next_questions", "content": "[...]"},
            {"type": "consolidated_data", "content": [{"link": "...", "type": "link"}]}
        ]
    """

    TOOL_TYPE_MAPPING = {
        "generate_pdf_tool": {"key": "detail.content.content", "type": "link"},
        "generate_csv_tool": {"key": "detail.content.content", "type": "link"},
        "execute_query_tool": {"key": "detail.content.full_data_csv_file_url", "type": "link"},
        "run_code_and_visualize_tool": {"key": "detail.content", "type": "chart"},
    }

    def __init__(self):
        """Initialize assistant message buffer."""
        self.current_type: Optional[str] = None
        self.current_chunks: List[str] = []
        self.structured_events: List[Dict[str, Any]] = []
        self.consolidated_data: List[Dict[str, Any]] = []

    def process_event(self, event: Dict[str, Any]) -> None:
        """
        Process a streaming event and add it to the buffer.

        Groups consecutive streaming/supervisor_streaming events together.
        Other events are added as individual structured blocks.

        Args:
            event: The event dictionary to process
        """
        event_type = event.get("type")
        is_same_type = event_type == self.current_type

        if not is_same_type:
            self._flush()
            self.current_type = event_type

        if event_type in ("streaming", "supervisor_streaming"):
            self.current_chunks.append(event.get("content", ""))
        else:
            self.structured_events.append(event)

        self._append_consolidated_links(event)

    def _flush(self) -> None:
        """Flush accumulated streaming chunks as a single content block."""
        if self.current_type in ("streaming", "supervisor_streaming") and self.current_chunks:
            self.structured_events.append({
                "type": self.current_type,
                "content": "".join(self.current_chunks)
            })
        self.current_chunks = []

    def get_json_content(self) -> List[Dict[str, Any]]:
        """
        Get the accumulated content as a list of structured blocks.

        Flushes any pending streaming chunks and appends consolidated data.

        Returns:
            List of content block dictionaries ready for DB storage
        """
        self._flush()

        if self.consolidated_data:
            self.structured_events.append({
                "type": "consolidated_data",
                "content": self.consolidated_data
            })

        return self.structured_events

    def _append_consolidated_links(self, event: Dict[str, Any]) -> None:
        """
        Extract and accumulate links/charts from tool outputs.

        Parses toolUsed events for known tool types and extracts
        file links or chart data for the consolidated_data section.

        Args:
            event: The event to extract links from
        """
        try:
            event_type = event.get("type")
            tool_name = event.get("name")

            if event_type != "toolUsed" or tool_name not in self.TOOL_TYPE_MAPPING:
                return

            mapping = self.TOOL_TYPE_MAPPING[tool_name]
            object_type = mapping["type"]
            keys = mapping["key"].split(".")

            value = event
            for i, key in enumerate(keys):
                value = value[key]
                if isinstance(value, str) and i < len(keys) - 1:
                    value = json.loads(value)

            if not value:
                return

            if object_type == "link":
                import os
                filename = os.path.basename(str(value))
                name, ext = os.path.splitext(filename)
                data = {
                    "filename": filename,
                    "extension": ext,
                    "filetype": ext.lstrip("."),
                    "link": value,
                    "type": object_type
                }
            else:
                data = {
                    "type": object_type,
                    "data": value
                }

            self.consolidated_data.append(data)

        except Exception:
            pass

    def clear(self) -> None:
        """Clear the buffer."""
        self.current_type = None
        self.current_chunks = []
        self.structured_events = []
        self.consolidated_data = []

    def is_empty(self) -> bool:
        """Check if buffer has any content."""
        return len(self.structured_events) == 0 and len(self.current_chunks) == 0


def parse_redis_chunk(data: Dict[bytes, bytes]) -> Dict[str, Any]:
    """
    Parse a Redis stream chunk.

    Args:
        data: Raw Redis stream entry data

    Returns:
        Parsed dictionary
    """
    parsed = {}
    for key, value in data.items():
        key_str = key.decode() if isinstance(key, bytes) else key
        value_str = value.decode() if isinstance(value, bytes) else value

        if key_str == "data":
            try:
                parsed[key_str] = json.loads(value_str)
            except json.JSONDecodeError:
                parsed[key_str] = value_str
        else:
            parsed[key_str] = value_str

    return parsed
