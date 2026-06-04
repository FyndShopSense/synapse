"""
Response handler for Synapse agents.

Provides streaming response handling and formatting.
"""

import json
from typing import Any, Dict, List, Optional

from synapse.core.logging import get_logger

logger = get_logger(__name__)


class ResponseHandler:
    """
    Handles streaming responses from agents.

    Processes events and formats responses for tools and agents.
    """

    def __init__(
        self,
        tools: Optional[Dict[str, Any]] = None,
        agents: Optional[Dict[str, Any]] = None,
        exclude_tags: Optional[List[str]] = None,
        model_name: Optional[str] = None,
        provider: Optional[str] = None,
    ):
        """
        Initialize ResponseHandler.

        Args:
            tools: Dictionary of tool entries
            agents: Dictionary of agent entries
            exclude_tags: Tags to exclude from processing
            model_name: Model name for stream handling
            provider: Provider name for stream handling
        """
        self.tools = tools or {}
        self.agents = agents or {}
        self.exclude_tags = exclude_tags or list(self.agents)
        self.run_id_tool_name_mapping: Dict[str, str] = {}
        self.is_streaming = False
        self.current_content = ""

    def _substitute_dict_values(
        self,
        obj: Any,
        params: Dict[str, Any],
        content: Optional[str] = None
    ) -> Any:
        """
        Recursively substitute values in dictionaries, lists, and strings.

        Args:
            obj: Object to process
            params: Dictionary of parameters to substitute
            content: Content string for $content placeholder

        Returns:
            Object with substitutions applied
        """
        if isinstance(obj, dict):
            result = {}
            for key, value in obj.items():
                result[key] = self._substitute_dict_values(value, params, content)
            return result
        elif isinstance(obj, list):
            return [self._substitute_dict_values(item, params, content) for item in obj]
        elif isinstance(obj, str):
            if content is not None and "$content" in obj:
                obj = obj.replace("$content", content)

            try:
                for key, value in params.items():
                    placeholder = f"${key}"
                    if placeholder in obj:
                        if isinstance(value, (dict, list)):
                            replacement = json.dumps(value)
                        else:
                            replacement = str(value)
                        obj = obj.replace(placeholder, replacement)
            except Exception:
                pass

            return obj
        else:
            return obj

    async def handle_response(
        self,
        event: Dict[str, Any],
        last_tool: str = ""
    ) -> Optional[str]:
        """
        Handle a streaming event and return formatted response.

        Args:
            event: Event dictionary from agent streaming
            last_tool: Name of the last tool used

        Returns:
            JSON string response or None
        """
        kind = event.get("event", "")

        if kind == "on_chat_model_stream":
            return self._handle_stream_event(event)

        if kind == "on_tool_start":
            return self._handle_tool_start(event)

        if kind == "on_tool_end":
            return await self._handle_tool_end(event, last_tool)

        return None

    def _handle_stream_event(self, event: Dict[str, Any]) -> Optional[str]:
        """
        Handle chat model streaming event.

        Args:
            event: Stream event

        Returns:
            JSON response or None
        """
        data = event.get("data", {})
        chunk = data.get("chunk")

        if chunk and hasattr(chunk, "content"):
            content = chunk.content
            if content:
                self.current_content += content
                return json.dumps({
                    "type": "stream",
                    "content": content,
                })

        return None

    def _handle_tool_start(self, event: Dict[str, Any]) -> Optional[str]:
        """
        Handle tool start event.

        Args:
            event: Tool start event

        Returns:
            JSON response or None
        """
        self.is_streaming = False
        is_agent = False
        params = {}

        metadata = event.get("metadata", {})
        if "__handoff_destination" in metadata:
            registry = self.agents.get(metadata["__handoff_destination"])
            is_agent = True
        else:
            registry = self.tools.get(event.get("name", ""))
            self.run_id_tool_name_mapping[event.get("run_id", "")] = event.get("name", "")

        if registry:
            response_format = registry.get("response_format", {}).copy()
            response_format["type"] = "agentUsed" if is_agent else "toolStart"
            params = event.get("data", {}).get("input", {})

            response_format = self._substitute_dict_values(response_format, params)
            response_format["run_id"] = event.get("run_id")

            return json.dumps(response_format)

        return None

    async def _handle_tool_end(
        self,
        event: Dict[str, Any],
        last_tool: str
    ) -> Optional[str]:
        """
        Handle tool end event.

        Args:
            event: Tool end event
            last_tool: Name of the last tool

        Returns:
            JSON response or None
        """
        output = event.get("data", {}).get("output")

        if output is None:
            return None

        self.is_streaming = False
        tool_name = self.run_id_tool_name_mapping.get(event.get("run_id", ""))
        registry = self.tools.get(tool_name)

        if registry:
            response_format = registry.get("response_format", {}).copy()
            response_format["type"] = "toolUsed"
            params = event.get("data", {}).get("input", {})

            content = None
            if hasattr(output, "content"):
                if isinstance(output.content, (dict, list)):
                    content = json.dumps(output.content)
                else:
                    content = str(output.content)

            if hasattr(output, "tool_call_id"):
                response_format["call_id"] = output.tool_call_id

            message = self._substitute_dict_values(
                response_format.get("message", {}),
                params
            )

            try:
                content_json = json.loads(content) if content else None
            except (json.JSONDecodeError, TypeError):
                content_json = content

            detail = self._substitute_dict_values(
                response_format.get("detail", {}),
                content_json if isinstance(content_json, dict) else {},
                content
            )
            detail = self._substitute_dict_values(detail, params)

            response_format.update({
                "message": message,
                "detail": detail,
                "run_id": event.get("run_id"),
            })

            return json.dumps(response_format)

        return None


async def response_handler(
    event: Dict[str, Any],
    last_tool: str = "",
    tools: Optional[Dict[str, Any]] = None,
    agents: Optional[Dict[str, Any]] = None,
    model_name: Optional[str] = None,
    provider: Optional[str] = None,
) -> Optional[str]:
    """
    Handle a streaming event (backward compatibility function).

    Args:
        event: Event to handle
        last_tool: Name of last tool used
        tools: Dictionary of tools
        agents: Dictionary of agents
        model_name: Model name
        provider: Provider name

    Returns:
        JSON response or None
    """
    handler = ResponseHandler(
        tools=tools,
        agents=agents,
        model_name=model_name,
        provider=provider,
    )
    return await handler.handle_response(event, last_tool)
