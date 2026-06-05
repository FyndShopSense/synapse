"""Utility Agent

A simple agent with calculator and weather tools for testing.
"""

from typing import Any, Dict, List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool
from langgraph.prebuilt import create_react_agent

from synapse.ai_genetic import ModelManager
from synapse.ai_genetic.core.base_agent import BaseAgent
from synapse.ai_genetic.agents.utility_agent.tools.utility_tools import (
    create_calculator_tool,
    create_weather_tool,
)
from synapse.ai_genetic.agents.utility_agent.registry import tools as tools_registry


UTILITY_SYSTEM_PROMPT = """You are a friendly and helpful assistant. You can have natural conversations and also help with specific tasks using your tools.

## Your Personality

- Be warm, friendly, and conversational
- Respond naturally to greetings, small talk, and general questions
- You don't need to use tools for every message - just chat naturally when appropriate

## Available Tools (use only when needed)

1. **calculate** - For math calculations (add, subtract, multiply, divide)
2. **get_weather** - For weather lookups in any city

## Guidelines

- For casual conversation (greetings, how are you, etc.) - just respond naturally, no tools needed
- For math questions - use the calculate tool
- For weather questions - use the get_weather tool
- Always be helpful and friendly in your responses
"""


class UtilityAgent(BaseAgent):
    """Simple utility agent with calculator and weather tools.

    Use agent_name="utility_agent" to run this agent.

    Example queries:
    - "What is 25 * 4?"
    - "Calculate 100 divided by 5"
    - "What's the weather in Tokyo?"
    - "Add 15 and 27"
    """

    name = "utility_agent"
    description = (
        "A utility agent with calculator and weather tools. "
        "Can perform math calculations and look up weather for cities."
    )

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        model: Optional[BaseChatModel] = None,
    ):
        super().__init__(
            self.name,
            self.description,
            UTILITY_SYSTEM_PROMPT,
            config,
        )

        self.model_manager = ModelManager(**config) if config else None
        self.model = model
        if model is None and self.model_manager:
            self.model = self.model_manager.get_model(
                model_name=self.config.get("model_name", "gpt-4o"),
                provider=self.config.get("model_provider"),
            )

    async def list_tools(self) -> List[BaseTool]:
        """List tools available to this agent."""
        tools = []

        # Core tools
        calculator = await create_calculator_tool()
        weather = await create_weather_tool()
        tools.extend([calculator, weather])

        # MCP tools (if configured)
        mcp_tools = await self.get_mcp_tools()
        tools.extend(mcp_tools)

        return tools

    async def get_tools_dict(self) -> Dict[str, Any]:
        """Get tools as a dictionary for response handling."""
        return tools_registry

    async def create_agent(self) -> "UtilityAgent":
        """Create and configure the underlying LangGraph agent."""
        tools = await self.list_tools()

        self.agent = create_react_agent(
            model=self.model,
            name=self.name,
            prompt=SystemMessage(self.system_prompt),
            tools=tools,
        ).with_config({"tags": [self.name]})

        return self
