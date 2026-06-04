"""
Synapse Tools Module

Provides tool registration and management for agents.
"""

from synapse.tools.base import BaseTool, tool
from synapse.tools.registry import ToolRegistry, register_tool, get_tool

__all__ = [
    "BaseTool",
    "tool",
    "ToolRegistry",
    "register_tool",
    "get_tool",
]
