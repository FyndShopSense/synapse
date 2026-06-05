"""
Schemas for streaming service.

Provides input/output schemas for streaming operations.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class StreamEventType(str, Enum):
    """Types of streaming events."""

    THREAD_CREATED = "thread_created"
    USER_MESSAGE_CREATED = "user_message_created"
    STREAM_START = "stream_start"
    STREAM = "stream"
    STREAMING = "streaming"
    SUPERVISOR_STREAMING = "supervisor_streaming"
    STREAM_END = "stream_end"
    TOOL_START = "tool_start"
    TOOL_USED = "tool_used"
    AGENT_USED = "agent_used"
    ASSISTANT_MESSAGE_CREATED = "assistant_message_created"
    AI_MESSAGE_CREATED = "ai_message_created"
    CONSOLIDATED_DATA = "consolidated_data"
    PROMPT_ENHANCED = "prompt_enhanced"
    ERROR = "error"


class QuestionSchema(BaseModel):
    """Input schema for streaming questions."""

    message: str = Field(..., description="User message content")
    model: Optional[str] = Field(None, description="Model to use for generation")
    model_provider: Optional[str] = Field(
        None,
        description="Model provider: 'openai', 'anthropic', 'anthropic-vertex'. "
                    "Required for new/unknown models. Auto-detected for known models."
    )
    direct_llm: bool = Field(
        False,
        description="If True, bypass agents and call LLM directly. "
                    "Simpler path without tools or agent orchestration."
    )
    mcp_configs: Optional[Dict[str, Any]] = Field(
        None,
        description="MCP server configs for langchain_mcp_adapters. "
                    "Format: {'server_name': {'transport': 'streamable_http', 'url': '...'}}. "
                    "Example for Zapier: {'zapier': {'transport': 'streamable_http', "
                    "'url': 'https://mcp.zapier.com/api/v1/connect?token=YOUR_TOKEN'}}",
    )
    product: str = Field(..., description="Product identifier")
    thread_id: Optional[str] = Field(None, description="Existing thread ID")
    agent_type: str = Field("conversational", description="Type of agent (analytics/conversational)")
    agent_name: Optional[str] = Field(None, description="Specific agent name to use (e.g., web_search_agent)")
    parent_message_id: Optional[str] = Field(None, description="Parent message for branching")
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Additional metadata")


STREAM_TOKEN = "x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3"


class StreamEvent(BaseModel):
    """A streaming event sent to clients."""

    type: StreamEventType
    data: Dict[str, Any] = Field(default_factory=dict)

    def to_sse(self) -> str:
        """Format as Server-Sent Event with token prefix."""
        import json
        # Flatten the structure: use 'content' instead of nested 'data'
        output = {"type": self.type.value}

        # Map data fields to content for simpler structure
        if self.data:
            if len(self.data) == 1:
                # Single field - use 'content' key
                key = list(self.data.keys())[0]
                output["content"] = self.data[key]
            else:
                # Multiple fields - include all
                output.update(self.data)

        return f"{STREAM_TOKEN}: {json.dumps(output)}"


class StreamingTaskInput(BaseModel):
    """Input for streaming task workflow."""

    thread_id: str
    message_id: str
    agent_type: str
    model: Optional[str] = None
    product: str
    user_data: Dict[str, Any] = Field(default_factory=dict)
    stream_key: str
    metadata: Optional[Dict[str, Any]] = Field(default_factory=dict)


class StreamingTaskResult(BaseModel):
    """Result from streaming task workflow."""

    success: bool
    assistant_message_id: Optional[str] = None
    content: Optional[str] = None
    error: Optional[str] = None
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list)


class StreamChunk(BaseModel):
    """A chunk of streaming data stored in Redis."""

    type: str
    content: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    timestamp: float

    def to_dict(self) -> Dict[str, str]:
        """Convert to Redis-compatible dict (all string values)."""
        import json
        result = {
            "type": self.type,
            "timestamp": str(self.timestamp),
        }
        if self.content is not None:
            result["content"] = self.content
        if self.data is not None:
            result["data"] = json.dumps(self.data)
        return result

    @classmethod
    def from_redis(cls, data: Dict[bytes, bytes]) -> "StreamChunk":
        """Parse from Redis stream entry."""
        import json
        parsed = {k.decode(): v.decode() for k, v in data.items()}
        return cls(
            type=parsed["type"],
            content=parsed.get("content"),
            data=json.loads(parsed["data"]) if "data" in parsed else None,
            timestamp=float(parsed["timestamp"]),
        )
