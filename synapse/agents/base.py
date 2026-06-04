"""
Base agent class for Synapse library.

Provides abstract base class for creating AI agents.
"""

from abc import ABC, abstractmethod
from string import Template
from typing import Any, AsyncGenerator, Dict, List, Optional, Union

from synapse.core.config import SynapseConfig
from synapse.core.logging import get_logger, generate_request_id, set_request_id
from synapse.agents.response_handler import ResponseHandler


class BaseAgent(ABC):
    """
    Abstract base class for AI agents.

    Provides common functionality for agent execution, including
    streaming responses and tool handling.
    """

    name: str = "base_agent"
    description: str = "Base agent"

    def __init__(
        self,
        name: Optional[str] = None,
        description: Optional[str] = None,
        system_prompt: Optional[Union[str, Template]] = None,
        config: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize BaseAgent.

        Args:
            name: Agent name
            description: Agent description
            system_prompt: System prompt template
            config: Configuration dictionary
        """
        if name:
            self.name = name
        if description:
            self.description = description

        self.system_prompt = system_prompt
        self.config = config or {}
        self.agent = None

        if isinstance(config, dict):
            self.config_obj = SynapseConfig(config)
        elif isinstance(config, SynapseConfig):
            self.config_obj = config
        else:
            self.config_obj = SynapseConfig({})

        self.config_obj.auto_configure_logging()
        self.logger = get_logger(f"synapse.{self.name}")

    async def run(self, data: Dict[str, Any]) -> AsyncGenerator[str, None]:
        """
        Run the agent with streaming responses.

        Args:
            data: Input data containing messages and configuration

        Yields:
            Streaming response chunks as JSON strings

        Raises:
            Exception: If agent execution fails
        """
        request_id = None
        if data and isinstance(data, dict):
            request_id = data.get("request_id")

        if not request_id:
            request_id = generate_request_id()
            if data is None:
                data = {}
            data["request_id"] = request_id

        set_request_id(request_id)

        try:
            self.logger.info(
                "Starting Agent run",
                request_id=request_id,
                data_keys=list(data.keys()) if data else [],
            )

            tools = await self.get_tools_dict()
            agents = await self.get_agents_dict()

            model_name = self.config.get("model_name")

            response_handler = ResponseHandler(
                tools=tools,
                agents=agents,
                model_name=model_name,
            )

            if self.agent is None:
                await self.create_agent()

            last_tool = ""
            async for event in self.agent.astream_events(
                {"messages": data.get("messages", [])},
                self.config.get("stream_config", None)
            ):
                kind = event["event"]
                if kind == "on_tool_start":
                    self.logger.info(
                        "Parameters to tool",
                        tool_name=event["name"],
                        request_id=request_id,
                        parameters=str(event["data"]["input"]),
                    )
                    last_tool = event["name"]

                response = await response_handler.handle_response(
                    event=event,
                    last_tool=last_tool
                )
                if response:
                    self.logger.debug(
                        "Generated response",
                        response_length=len(response),
                        request_id=request_id,
                    )
                    yield response

            self.logger.info("Agent run completed successfully", request_id=request_id)

        except Exception as e:
            self.logger.error(
                "Agent run failed",
                error=str(e),
                error_type=type(e).__name__,
                request_id=request_id,
                exc_info=True,
            )
            raise e

    @abstractmethod
    async def list_tools(self) -> List[Any]:
        """
        List tools available to this agent.

        Returns:
            List of tool instances
        """
        pass

    @abstractmethod
    async def create_agent(self) -> "BaseAgent":
        """
        Create and configure the underlying agent.

        Returns:
            Self for chaining
        """
        pass

    async def ainvoke(self, data: Dict[str, Any]) -> Any:
        """
        Invoke the agent non-streaming.

        Args:
            data: Dictionary containing 'messages' key

        Returns:
            Final response from the agent
        """
        request_id = data.get("request_id") if data else None
        if not request_id:
            request_id = generate_request_id()
            if data is None:
                data = {}
            data["request_id"] = request_id

        set_request_id(request_id)

        try:
            if self.agent is None:
                await self.create_agent()

            result = await self.agent.ainvoke({"messages": data.get("messages", [])})
            self.logger.info("Agent ainvoke completed successfully", request_id=request_id)
            return result

        except Exception as e:
            self.logger.error(
                "Agent ainvoke failed",
                error=str(e),
                error_type=type(e).__name__,
                request_id=request_id,
                exc_info=True,
            )
            raise e

    async def get_agent(self) -> Any:
        """
        Get the agent instance, creating it if necessary.

        Returns:
            Agent instance
        """
        if self.agent is None:
            await self.create_agent()
        return self.agent

    async def get_tools_dict(self) -> Dict[str, Any]:
        """
        Get tools as a dictionary for response handling.

        Override in subclasses to provide tool registry.

        Returns:
            Dictionary mapping tool names to tool entries
        """
        return {}

    async def get_agents_dict(self) -> Dict[str, Any]:
        """
        Get sub-agents as a dictionary for response handling.

        Override in subclasses to provide agent registry.

        Returns:
            Dictionary mapping agent names to agent entries
        """
        return {}

    def get_system_prompt(self, **kwargs) -> str:
        """
        Get the formatted system prompt.

        Args:
            **kwargs: Variables for template substitution

        Returns:
            Formatted system prompt string
        """
        if isinstance(self.system_prompt, Template):
            return self.system_prompt.substitute(**kwargs)
        return self.system_prompt or ""
