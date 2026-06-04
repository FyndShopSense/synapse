"""
Base tool interface for Synapse library.

Provides base classes and decorators for creating tools.
"""

from abc import ABC, abstractmethod
from functools import wraps
from typing import Any, Callable, Dict, List, Optional, Type, Union

from pydantic import BaseModel


class ToolInput(BaseModel):
    """Base class for tool input schemas."""
    pass


class ToolOutput(BaseModel):
    """Base class for tool output schemas."""
    content: Any
    artifact: Optional[Any] = None


class BaseTool(ABC):
    """
    Abstract base class for tools.

    Tools are callable functions that can be used by agents to
    perform specific actions or retrieve information.
    """

    name: str
    description: str
    args_schema: Optional[Type[BaseModel]] = None

    def __init__(
        self,
        name: Optional[str] = None,
        description: Optional[str] = None,
        args_schema: Optional[Type[BaseModel]] = None,
    ):
        """
        Initialize BaseTool.

        Args:
            name: Tool name (overrides class attribute)
            description: Tool description (overrides class attribute)
            args_schema: Pydantic model for input validation
        """
        if name:
            self.name = name
        if description:
            self.description = description
        if args_schema:
            self.args_schema = args_schema

    @abstractmethod
    async def _run(self, **kwargs) -> Any:
        """
        Execute the tool logic.

        Args:
            **kwargs: Tool input parameters

        Returns:
            Tool output
        """
        pass

    async def __call__(self, **kwargs) -> Any:
        """
        Call the tool.

        Validates input if args_schema is defined.

        Args:
            **kwargs: Tool input parameters

        Returns:
            Tool output
        """
        if self.args_schema:
            validated_input = self.args_schema(**kwargs)
            return await self._run(**validated_input.model_dump())
        return await self._run(**kwargs)

    def get_schema(self) -> Dict[str, Any]:
        """
        Get the tool schema for LLM consumption.

        Returns:
            Dictionary describing the tool
        """
        schema = {
            "name": self.name,
            "description": self.description,
        }

        if self.args_schema:
            schema["parameters"] = self.args_schema.model_json_schema()

        return schema


class FunctionTool(BaseTool):
    """
    Tool wrapper for async functions.

    Wraps an async function as a tool with optional response format.
    """

    def __init__(
        self,
        func: Callable,
        name: Optional[str] = None,
        description: Optional[str] = None,
        args_schema: Optional[Type[BaseModel]] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize FunctionTool.

        Args:
            func: Async function to wrap
            name: Tool name
            description: Tool description
            args_schema: Input schema
            response_format: Response format for streaming
        """
        self._func = func
        self.response_format = response_format or {}

        super().__init__(
            name=name or func.__name__,
            description=description or func.__doc__ or "",
            args_schema=args_schema,
        )

    async def _run(self, **kwargs) -> Any:
        """Execute the wrapped function."""
        return await self._func(**kwargs)


def tool(
    name: Optional[str] = None,
    description: Optional[str] = None,
    args_schema: Optional[Type[BaseModel]] = None,
    response_format: Optional[Dict[str, Any]] = None,
) -> Callable:
    """
    Decorator to create a tool from an async function.

    Args:
        name: Tool name (defaults to function name)
        description: Tool description (defaults to docstring)
        args_schema: Pydantic model for input validation
        response_format: Response format for streaming

    Returns:
        Decorator function

    Example:
        @tool(name="my_tool", description="Does something useful")
        async def my_tool(param: str) -> str:
            return f"Processed: {param}"
    """
    def decorator(func: Callable) -> FunctionTool:
        return FunctionTool(
            func=func,
            name=name,
            description=description,
            args_schema=args_schema,
            response_format=response_format,
        )
    return decorator


def create_tool(
    func: Callable,
    name: Optional[str] = None,
    description: Optional[str] = None,
    args_schema: Optional[Type[BaseModel]] = None,
    response_format: Optional[Dict[str, Any]] = None,
) -> FunctionTool:
    """
    Create a tool from an async function.

    Args:
        func: Async function to wrap
        name: Tool name
        description: Tool description
        args_schema: Input schema
        response_format: Response format

    Returns:
        FunctionTool instance
    """
    return FunctionTool(
        func=func,
        name=name,
        description=description,
        args_schema=args_schema,
        response_format=response_format,
    )
