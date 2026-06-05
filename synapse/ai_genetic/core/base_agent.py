from abc import ABC, abstractmethod
from string import Template
from typing import Union, AsyncGenerator, Any, List

from langchain_core.tools import BaseTool

from synapse.ai_genetic.strategies.tool_response.generic import ResponseHandler
from synapse.ai_genetic.core.logging import generate_request_id, set_request_id
from synapse.ai_genetic.core.config import AIGeneticConfig, auto_configure_logging
from synapse.ai_genetic.core.logging import get_logger


class BaseAgent(ABC):
    def __init__(
        self,
        name: str,
        description: str,
        system_prompt: Union[str, Template],
        config: dict = None,
    ):
        self.name = name
        self.description = description
        self.system_prompt = system_prompt
        self.config = config or {}
        self.agent = None

        # configure logging
        # Convert dict config to AIGeneticConfig if needed
        if isinstance(config, dict):
            self.config_obj = AIGeneticConfig(config)
        elif isinstance(config, AIGeneticConfig):
            self.config_obj = config

        # Auto-configure logging if not already configured
        auto_configure_logging(self.config_obj)

        self.logger = get_logger(f"ai_genetic.{self.name}")

        # Initialize MCP service if mcp_configs provided
        self._mcp_service = None
        if self.config.get("mcp_configs"):
            from synapse.ai_genetic.services import MCPService
            self._mcp_service = MCPService(self.config.get("mcp_configs"))

    async def get_mcp_tools(self) -> List[BaseTool]:
        """Get MCP tools if mcp_configs were provided.

        Returns:
            List of MCP tools, or empty list if no MCP service.
        """
        if self._mcp_service and self._mcp_service.is_available():
            return await self._mcp_service.get_tools()
        return []

    async def run(self, data: dict) -> AsyncGenerator:
        # logging and monitoring
        request_id = None
        if data and isinstance(data, dict):
            request_id = data.get("request_id")

        if not request_id:
            request_id = generate_request_id()
            if data is None:
                data = {}
            data["request_id"] = request_id

        # Set request ID in context for logging
        set_request_id(request_id)

        try:
            self.logger.info(
                "Starting Agent run",
                request_id=request_id,
                data_keys=list(data.keys()) if data else [],
            )

            # Get tools and agents from the inherited class
            tools = await self.get_tools_dict()
            agents = await self.get_agents_dict()

            # Get model information for the response handler
            model_name = self.config.get("model_name")
            provider = None  # Let the factory determine provider from model name
            
            # Get browser agent instance for screenshot functionality
            # If this is a supervisor, it may have a browser_agent_instance
            browser_agent = getattr(self, 'browser_agent_instance', None)
            
            response_handler = ResponseHandler(
                tools=tools, 
                agents=agents, 
                model_name=model_name, 
                provider=provider,
                browser_agent=browser_agent
            )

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
                    event=event, last_tool=last_tool
                )
                if response:
                    self.logger.debug(
                        "Generated response",
                        response_length=len(response),
                        request_id=request_id,
                    )
                    yield response

            # Cleanup browser agent MCP session
            if browser_agent:
                try:
                    await browser_agent.cleanup()
                    self.logger.info("Browser agent cleanup completed")
                except Exception as e:
                    self.logger.warning(f"Browser agent cleanup failed: {e}")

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
    async def list_tools(self) -> list[BaseTool]:
        pass

    @abstractmethod
    async def create_agent(self):
        pass

    async def ainvoke(self, data: dict) -> Union[str, dict, Any]:
        """Invoke the agent non-streaming and return the final response.
        
        Args:
            data: Dictionary containing 'messages' key with list of messages
            
        Returns:
            - If structured_response exists: Returns the structured response (dict or Pydantic model)
            - Otherwise: Returns the full result dict from the agent
        """
        request_id = data.get("request_id") if data else None
        if not request_id:
            request_id = generate_request_id()
            if data is None:
                data = {}
            data["request_id"] = request_id

        set_request_id(request_id)

        try:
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

    async def get_agent(self):
        if self.agent is None:
            await self.create_agent()
        return self.agent

    async def get_tools_dict(self) -> dict:
        """Get tools as a dictionary for response handling. Override in subclasses if needed."""
        return {}

    async def get_agents_dict(self) -> dict:
        """Get agents as a dictionary for response handling. Override in subclasses if needed."""
        return {}
