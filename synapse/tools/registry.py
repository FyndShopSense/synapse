"""
Tool registry for Synapse library.

Provides registration and retrieval of tools with response formats.
"""

from typing import Any, Callable, Dict, List, Optional, Type, Union

from pydantic import BaseModel

from synapse.tools.base import BaseTool, FunctionTool


class ToolRegistry:
    """
    Registry for managing tools.

    Stores tools with their response formats for streaming.
    """

    def __init__(self):
        """Initialize ToolRegistry."""
        self._tools: Dict[str, Dict[str, Any]] = {}

    def register(
        self,
        tool: Union[BaseTool, Callable],
        name: Optional[str] = None,
        description: Optional[str] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Register a tool.

        Args:
            tool: Tool instance or async function
            name: Tool name (required for functions)
            description: Tool description
            response_format: Response format for streaming
        """
        if isinstance(tool, BaseTool):
            tool_name = name or tool.name
            tool_desc = description or tool.description
            tool_instance = tool
            resp_format = response_format or getattr(tool, 'response_format', {})
        else:
            tool_name = name or tool.__name__
            tool_desc = description or tool.__doc__ or ""
            tool_instance = FunctionTool(
                func=tool,
                name=tool_name,
                description=tool_desc,
                response_format=response_format,
            )
            resp_format = response_format or {}

        self._tools[tool_name] = {
            "name": tool_name,
            "description": tool_desc,
            "tool": tool_instance,
            "response_format": resp_format,
        }

    def get(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Get a tool by name.

        Args:
            name: Tool name

        Returns:
            Tool entry dictionary or None
        """
        return self._tools.get(name)

    def get_tool(self, name: str) -> Optional[BaseTool]:
        """
        Get a tool instance by name.

        Args:
            name: Tool name

        Returns:
            Tool instance or None
        """
        entry = self._tools.get(name)
        return entry["tool"] if entry else None

    def get_response_format(self, name: str) -> Dict[str, Any]:
        """
        Get response format for a tool.

        Args:
            name: Tool name

        Returns:
            Response format dictionary
        """
        entry = self._tools.get(name)
        return entry.get("response_format", {}) if entry else {}

    def list_tools(self) -> List[str]:
        """
        List all registered tool names.

        Returns:
            List of tool names
        """
        return list(self._tools.keys())

    def get_all(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all registered tools.

        Returns:
            Dictionary of all tool entries
        """
        return self._tools.copy()

    def to_langchain_tools(self) -> List[BaseTool]:
        """
        Get all tools as a list.

        Returns:
            List of tool instances
        """
        return [entry["tool"] for entry in self._tools.values()]

    def clear(self) -> None:
        """Clear all registered tools."""
        self._tools.clear()

    def __contains__(self, name: str) -> bool:
        """Check if a tool is registered."""
        return name in self._tools

    def __len__(self) -> int:
        """Get number of registered tools."""
        return len(self._tools)


_global_registry = ToolRegistry()


def register_tool(
    tool: Optional[Union[BaseTool, Callable]] = None,
    name: Optional[str] = None,
    description: Optional[str] = None,
    response_format: Optional[Dict[str, Any]] = None,
) -> Union[Callable, None]:
    """
    Register a tool in the global registry.

    Can be used as a decorator or called directly.

    Args:
        tool: Tool instance or async function
        name: Tool name
        description: Tool description
        response_format: Response format

    Returns:
        Decorator if used without arguments, None otherwise

    Examples:
        # As decorator
        @register_tool(name="my_tool")
        async def my_tool():
            pass

        # Direct registration
        register_tool(my_tool_instance)
    """
    def decorator(func: Union[BaseTool, Callable]) -> Union[BaseTool, Callable]:
        _global_registry.register(
            tool=func,
            name=name,
            description=description,
            response_format=response_format,
        )
        return func

    if tool is not None:
        return decorator(tool)

    return decorator


def get_tool(name: str) -> Optional[BaseTool]:
    """
    Get a tool from the global registry.

    Args:
        name: Tool name

    Returns:
        Tool instance or None
    """
    return _global_registry.get_tool(name)


def get_tool_registry() -> ToolRegistry:
    """
    Get the global tool registry.

    Returns:
        Global ToolRegistry instance
    """
    return _global_registry


def create_response_format(
    name: str,
    description: str,
    message_template: Optional[Dict[str, Any]] = None,
    detail_template: Optional[Dict[str, Any]] = None,
    tip: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a response format for a tool.

    Args:
        name: Tool name
        description: Tool description
        message_template: Message template with $placeholders
        detail_template: Detail template with $placeholders
        tip: Tip to display during tool execution

    Returns:
        Response format dictionary
    """
    return {
        "message": message_template or {},
        "name": name,
        "type": "toolStart",
        "tip": tip or "",
        "detail": detail_template or {"content": "$content", "contentType": "string"},
    }
