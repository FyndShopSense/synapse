import json
import asyncio
from typing import Optional

from langchain_core.messages import ToolMessage
from synapse.ai_genetic.strategies.tool_response.stream_factory import StreamHandlerFactory
from synapse.ai_genetic.core.logging import get_logger
from synapse.ai_genetic.strategies.tool_response.tool_responses import specified_tools_response

logger = get_logger(__name__)


class ResponseHandler:
    def __init__(self, tools: dict = None, agents: dict = None, exclude_tags: list = None,
                 model_name: str = None, provider: str = None, browser_agent=None):
        self.tools = tools or {}
        self.agents = agents or {}
        self.exclude_tags = exclude_tags or list(self.agents)
        self.browser_agent = browser_agent  # Store browser agent reference

        # Create appropriate stream handler based on model/provider
        self.stream_handler = StreamHandlerFactory.create_handler(
            model_name=model_name,
            provider=provider,
            name="supervisor_agent"
        )
        self.run_id_tool_name_mapping = {}

    def _substitute_dict_values(self, obj, params: dict, content: str = None):
        """
        Recursively substitute values in dictionaries, lists, and strings.
        Replaces $key with values from params and $content with content.

        Args:
            obj: The object to process (dict, list, str, or other)
            params: Dictionary of parameters to substitute
            content: Content string to substitute for $content placeholder

        Returns:
            Object with all substitutions applied
        """
        if isinstance(obj, dict):
            result = {}
            for key, value in obj.items():
                result[key] = self._substitute_dict_values(value, params, content)
            return result
        elif isinstance(obj, list):
            return [self._substitute_dict_values(item, params, content) for item in obj]
        elif isinstance(obj, str):
            # Handle $content replacement
            if content is not None and '$content' in obj:
                obj = obj.replace('$content', content)

            # Handle $key replacements from params
            try:
                for key, value in params.items():
                    placeholder = f'${key}'
                    if placeholder in obj:
                        if isinstance(value, (dict, list)):
                            replacement = json.dumps(value)
                        else:
                            replacement = str(value)
                        obj = obj.replace(placeholder, replacement)
            except Exception as e:
                pass

            return obj
        else:
            return obj

    def _is_browser_tool(self, tool_name: str) -> bool:
        """Check if tool is a browser automation tool."""
        if not tool_name:
            return False

        # Get browser tools from registry
        try:
            from synapse.ai_genetic.agents.browser_agent.registry import tools as browser_tools_registry
            browser_tools = set()
            for name in browser_tools_registry.keys():
                browser_tools.add(name)

            return tool_name in browser_tools
        except Exception:
            return False

    async def _add_screenshot_to_response(self, response_format: dict, tool_name: str) -> dict:
        """Add screenshot to response format if browser agent is available."""
        if not self.browser_agent or not hasattr(self.browser_agent, 'screenshot_service'):
            return response_format

        screenshot_service = self.browser_agent.screenshot_service
        if not screenshot_service:
            return response_format

        try:
            logger.info("📸 Capturing screenshot for tool: %s", tool_name)
            screenshot_url = await screenshot_service.capture_and_upload_screenshot()

            if screenshot_url:
                response_format["detail"]["screenshot"] = screenshot_url
                logger.info("✅ Screenshot added for %s: %s", tool_name, screenshot_url)
            else:
                logger.warning("⚠️ No screenshot captured for %s", tool_name)

        except Exception as e:
            logger.error("❌ Screenshot failed for %s: %s", tool_name, e)

        return response_format

    async def handle_response(self, event: dict, last_tool: str = ""):
        kind = event["event"]
        if kind == "on_chat_model_stream":
            return self.stream_handler.handle_stream_event(event, self.agents)

        if kind == "on_tool_start":
            self.stream_handler.is_sub_agent_streaming = False
            is_agent = False
            params = {}
            if "metadata" in event and "__handoff_destination" in event["metadata"]:
                registry = self.agents.get(event["metadata"]["__handoff_destination"])
                is_agent = True
            else:
                registry = self.tools.get(event["name"])
                self.run_id_tool_name_mapping.update({event['run_id']: event['name']})

            params = event.get("data", {}).get("input", {})

            if registry:
                response_format = registry.get("response_format", {}).copy()
                response_format["type"] = "agentUsed" if is_agent else "toolStart"

                # Apply dictionary-based substitution
                response_format = self._substitute_dict_values(response_format, params)
                response_format.update({"run_id": event.get("run_id")})
                return json.dumps(response_format)
            else:
                # Fallback for unregistered tools (e.g., MCP tools)
                tool_name = event.get("name", "unknown_tool")
                response_format = {
                    "type": "toolStart",
                    "name": tool_name,
                    "message": {"text": f"Using {tool_name}"},
                    "detail": params,
                    "run_id": event.get("run_id"),
                }
                return json.dumps(response_format)

        if kind == "on_tool_end":
            if "output" in event["data"] and isinstance(event["data"]["output"], ToolMessage):
                self.stream_handler.is_sub_agent_streaming = False
                tool_name = self.run_id_tool_name_mapping.get(event['run_id'])
                registry = self.tools.get(tool_name)
                if registry:
                    response_format = registry.get("response_format", {}).copy()
                    response_format["type"] = "toolUsed"
                    params = event.get("data", {}).get("input", {})
                    output = event.get("data", {}).get("output")

                    # Get content from output
                    content = None
                    if output and hasattr(output, 'content'):
                        if isinstance(output.content, (dict, list)):
                            content = json.dumps(output.content)
                        else:
                            content = str(output.content)
                    # Apply dictionary-based substitution
                    response_format["call_id"] = output.tool_call_id
                    message = self._substitute_dict_values(response_format["message"], params)
                    try:
                        content_json = json.loads(content)
                    except:
                        content_json = content
                    detail = self._substitute_dict_values(response_format["detail"], content_json, content)
                    detail = self._substitute_dict_values(detail, params)

                    response_format.update({
                        "message": message,
                        "detail": detail
                    })
                    response_format.update({"run_id": event.get("run_id")})
                    # Check if this is a browser tool and add screenshot
                    if self._is_browser_tool(last_tool):
                        try:
                            response_format = await self._add_screenshot_to_response(response_format, last_tool)
                        except Exception as e:
                            logger.error("❌ Screenshot failed for %s: %s", last_tool, e)

                    return json.dumps(response_format)
                elif last_tool in specified_tools_response:
                    response_format = specified_tools_response[last_tool].get("response_format", {}).copy()
                    output = event.get("data", {}).get("output")
                    content = None
                    if output:
                        # Check for artifact first (data not passed to LLM)
                        if hasattr(output, 'artifact') and output.artifact is not None:
                            if isinstance(output.artifact, (dict, list)):
                                content = json.dumps(output.artifact)
                            else:
                                content = str(output.artifact)
                        # Fall back to content if no artifact
                        elif hasattr(output, 'content'):
                            if isinstance(output.content, (dict, list)):
                                content = json.dumps(output.content)
                            else:
                                content = str(output.content)
                    response_format.update({
                        "content": content
                    })
                    return json.dumps(response_format)
                else:
                    # Fallback for unregistered tools (e.g., MCP tools)
                    output = event.get("data", {}).get("output")
                    content = None
                    if output:
                        if hasattr(output, 'artifact') and output.artifact is not None:
                            if isinstance(output.artifact, (dict, list)):
                                content = json.dumps(output.artifact)
                            else:
                                content = str(output.artifact)
                        elif hasattr(output, 'content'):
                            if isinstance(output.content, (dict, list)):
                                content = json.dumps(output.content)
                            else:
                                content = str(output.content)

                    response_format = {
                        "type": "toolUsed",
                        "name": tool_name or "unknown_tool",
                        "message": {"text": f"Completed {tool_name or 'tool'}"},
                        "detail": {"result": content},
                        "call_id": output.tool_call_id if output else None,
                        "run_id": event.get("run_id"),
                    }
                    return json.dumps(response_format)
        return None


# Backward compatibility function that creates a ResponseHandler instance
async def response_handler(event: dict, last_tool: str = "", tools: dict = None, agents: dict = None,
                           model_name: str = None, provider: str = None):
    """
    Backward compatibility function that creates a ResponseHandler instance.
    This function should be used when tools and agents are not available at import time.

    Args:
        event: The event to handle
        last_tool: Name of the last tool used
        tools: Dictionary of available tools
        agents: Dictionary of available agents
        model_name: The model name (e.g., "gpt-4o", "claude-3-5-sonnet-20240620")
        provider: The provider name (e.g., "openai", "anthropic")
    """
    handler = ResponseHandler(tools=tools, agents=agents, model_name=model_name, provider=provider)
    return await handler.handle_response(event, last_tool)
