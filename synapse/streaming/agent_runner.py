"""
Agent runner for Synapse streaming.

Runs agents directly and yields formatted streaming events.
Supports both ai-genetic agents and custom agents.
"""

from typing import Any, AsyncIterator, Callable, Dict, Optional, Protocol, Type, runtime_checkable

from synapse.core.logging import get_logger
from synapse.streaming.schemas import StreamEventType

logger = get_logger(__name__)


@runtime_checkable
class AgentProtocol(Protocol):
    """Protocol that agents must implement."""

    name: str

    async def create_agent(self) -> "AgentProtocol":
        """Initialize the agent."""
        ...

    async def run(self, data: dict) -> AsyncIterator[Dict[str, Any]]:
        """Stream agent execution."""
        ...

    async def ainvoke(self, data: dict) -> Any:
        """Non-streaming agent execution."""
        ...


class AgentRegistry:
    """
    Registry for loading agents by name.

    Supports:
    - ai-genetic agents (automatically loaded if available)
    - Custom registered agents

    Example:
        # Register a custom agent
        @AgentRegistry.register_decorator("my_agent")
        class MyAgent:
            name = "my_agent"
            async def create_agent(self): ...
            async def run(self, data): ...

        # Or register directly
        AgentRegistry.register("my_agent", MyAgent)

        # Then use it
        runner = AgentRunner(config)
        async for event in runner.run_agent("my_agent", messages):
            print(event)
    """

    _custom_agents: Dict[str, Type] = {}
    _ai_genetic_available: Optional[bool] = None
    _ai_genetic_registry: Optional[Dict] = None

    @classmethod
    def register(cls, name: str, agent_class: Type) -> None:
        """Register a custom agent class."""
        cls._custom_agents[name] = agent_class
        logger.info("agent_registered", name=name)

    @classmethod
    def register_decorator(cls, name: str):
        """
        Decorator to register an agent class.

        Example:
            @AgentRegistry.register_decorator("my_agent")
            class MyAgent:
                ...
        """
        def decorator(agent_class: Type) -> Type:
            cls.register(name, agent_class)
            return agent_class
        return decorator

    @classmethod
    def _load_ai_genetic(cls) -> Dict:
        """Load ai-genetic registry from synapse.ai_genetic module."""
        if cls._ai_genetic_registry is not None:
            return cls._ai_genetic_registry

        try:
            from synapse.ai_genetic.agents.registry import agents
            cls._ai_genetic_available = True
            cls._ai_genetic_registry = agents
            logger.info("ai_genetic_loaded", agent_count=len(agents))
            return agents
        except ImportError as e:
            cls._ai_genetic_available = False
            cls._ai_genetic_registry = {}
            logger.debug("ai_genetic_not_available", reason="import_error")
            return {}
        except Exception as e:
            cls._ai_genetic_available = False
            cls._ai_genetic_registry = {}
            logger.warning(
                "ai_genetic_load_failed",
                error=str(e),
                hint="ai-genetic may have missing dependencies",
            )
            return {}

    @classmethod
    def get_agent_class(cls, name: str) -> Optional[Type]:
        """
        Get agent class by name.

        Args:
            name: Agent name (e.g., "web_search_agent", "analytic_agent")

        Returns:
            Agent class or None if not found
        """
        # Custom agents take priority
        if name in cls._custom_agents:
            return cls._custom_agents[name]

        # Try loading from ai_genetic registry
        ai_genetic_agents = cls._load_ai_genetic()
        if name in ai_genetic_agents:
            return ai_genetic_agents[name]["class"]

        # Force retry loading ai_genetic if not found (handles import timing issues)
        if cls._ai_genetic_registry is not None and len(cls._ai_genetic_registry) == 0:
            cls._ai_genetic_registry = None  # Reset to retry
            ai_genetic_agents = cls._load_ai_genetic()
            if name in ai_genetic_agents:
                return ai_genetic_agents[name]["class"]

        # Try to load individual ai-genetic agent by name as last resort
        agent_class = cls._load_ai_genetic_agent_by_name(name)
        if agent_class:
            return agent_class

        return None

    @classmethod
    def _load_ai_genetic_agent_by_name(cls, name: str) -> Optional[Type]:
        """
        Try to load a specific ai-genetic agent without loading the full registry.

        This is useful when the full registry fails due to missing dependencies
        but individual agents might still work.
        """
        agent_modules = {
            "moodboard_agent": "synapse.ai_genetic.agents.moodboard_agent.agent",
            "utility_agent": "synapse.ai_genetic.agents.utility_agent.agent",
            "super_agent": "synapse.ai_genetic.orchestrators.super_agent",
        }

        agent_classes = {
            "moodboard_agent": "MoodboardAgent",
            "utility_agent": "UtilityAgent",
            "super_agent": "SuperAgent",
        }

        if name not in agent_modules:
            return None

        try:
            import importlib
            module = importlib.import_module(agent_modules[name])
            agent_class = getattr(module, agent_classes[name])
            logger.info("ai_genetic_agent_loaded", agent_name=name)
            return agent_class
        except Exception as e:
            logger.debug(
                "ai_genetic_agent_load_failed",
                agent_name=name,
                error=str(e),
            )
            return None

    @classmethod
    def list_agents(cls) -> Dict[str, str]:
        """
        List all available agents.

        Returns:
            Dict mapping agent name to description
        """
        agents = {}

        # Load ai-genetic agents first
        ai_genetic_agents = cls._load_ai_genetic()
        for name, info in ai_genetic_agents.items():
            agents[name] = info.get("description", "ai-genetic agent")

        # Custom agents override ai-genetic agents with same name
        for name, agent_cls in cls._custom_agents.items():
            desc = getattr(agent_cls, "description", "Custom agent")
            agents[name] = desc

        return agents

    @classmethod
    def ensure_loaded(cls) -> None:
        """Force load all agent registries. Call this at startup."""
        # Reset cache to force reload
        cls._ai_genetic_registry = None
        agents = cls._load_ai_genetic()
        logger.info("ensure_loaded_complete", agents=list(agents.keys()))


class AgentRunner:
    """
    Runs agents and yields formatted streaming events.

    Example:
        runner = AgentRunner(config={"model_name": "gpt-4o-mini", "openai_api_key": "..."})
        async for event in runner.run_agent("web_search_agent", messages):
            yield event
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize agent runner.

        Args:
            config: Configuration passed to agents (model_name, api keys, etc.)
        """
        self.config = config
        self._agent_cache: Dict[str, AgentProtocol] = {}

    async def get_agent(self, agent_name: str) -> AgentProtocol:
        """
        Get or create an agent instance.

        Args:
            agent_name: Name of the agent to load

        Returns:
            Initialized agent instance

        Raises:
            ValueError: If agent not found
        """
        if agent_name in self._agent_cache:
            return self._agent_cache[agent_name]

        agent_class = AgentRegistry.get_agent_class(agent_name)
        if agent_class is None:
            available = list(AgentRegistry.list_agents().keys())
            raise ValueError(
                f"Agent '{agent_name}' not found. Available: {available}"
            )

        agent = agent_class(config=self.config)
        await agent.create_agent()
        self._agent_cache[agent_name] = agent

        logger.info("agent_created", agent_name=agent_name)
        return agent

    async def run_agent(
        self,
        agent_name: str,
        messages: list,
        request_id: Optional[str] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Run an agent and yield raw events.

        Args:
            agent_name: Name of the agent to run
            messages: Conversation messages
            request_id: Optional request ID for tracing

        Yields:
            Raw event dictionaries from the agent
        """
        agent = await self.get_agent(agent_name)

        data = {"messages": messages}
        if request_id:
            data["request_id"] = request_id

        logger.info(
            "agent_run_start",
            agent_name=agent_name,
            message_count=len(messages),
        )

        try:
            async for event in agent.run(data):
                yield event
        except Exception as e:
            logger.error(
                "agent_run_error",
                agent_name=agent_name,
                error=str(e),
            )
            raise

    async def run_agent_streaming(
        self,
        agent_name: str,
        messages: list,
        request_id: Optional[str] = None,
    ) -> AsyncIterator[Dict[str, Any]]:
        """
        Run an agent and yield formatted streaming events.

        Processes raw agent events into standardized event format.

        Args:
            agent_name: Name of the agent to run
            messages: Conversation messages
            request_id: Optional request ID

        Yields:
            Formatted event dictionaries with type and data
        """
        yield {
            "type": StreamEventType.STREAM_START,
            "data": {"agent_name": agent_name},
        }

        full_content = ""
        tool_calls = []

        async for event in self.run_agent(agent_name, messages, request_id):
            formatted = self._format_agent_event(event)
            if formatted:
                if formatted["type"] == StreamEventType.STREAM:
                    full_content += formatted.get("content", "")

                if formatted["type"] == StreamEventType.TOOL_USED:
                    tool_calls.append(formatted.get("data", {}))

                yield formatted

        yield {
            "type": StreamEventType.STREAM_END,
            "data": {
                "full_content": full_content,
                "tool_calls": tool_calls,
            },
        }

    def _format_agent_event(self, event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Format raw agent event to standard event format.

        Handles both ai-genetic and LangGraph event formats.
        """
        if isinstance(event, str):
            return {
                "type": StreamEventType.STREAM,
                "content": event,
            }

        if isinstance(event, dict):
            event_type = event.get("event", "")

            if event_type == "on_chat_model_stream":
                chunk = event.get("data", {}).get("chunk")
                if chunk and hasattr(chunk, "content") and chunk.content:
                    return {
                        "type": StreamEventType.STREAM,
                        "content": chunk.content,
                    }

            elif event_type == "on_tool_start":
                return {
                    "type": StreamEventType.TOOL_START,
                    "data": {
                        "name": event.get("name", ""),
                        "input": event.get("data", {}).get("input", {}),
                    },
                }

            elif event_type == "on_tool_end":
                output = event.get("data", {}).get("output")
                tool_output = None
                if output and hasattr(output, "content"):
                    tool_output = output.content
                elif isinstance(output, str):
                    tool_output = output
                return {
                    "type": StreamEventType.TOOL_USED,
                    "data": {
                        "name": event.get("name", ""),
                        "output": tool_output,
                    },
                }

            # Handle ai-genetic formatted responses (already processed)
            if "type" in event and event["type"] in ["message", "tool", "agentStart"]:
                if event["type"] == "message":
                    content = event.get("message", "")
                    if content:
                        return {
                            "type": StreamEventType.STREAM,
                            "content": content,
                        }

                elif event["type"] == "tool":
                    return {
                        "type": StreamEventType.TOOL_USED,
                        "data": {
                            "name": event.get("name", ""),
                            "output": event.get("detail", {}),
                        },
                    }

                elif event["type"] == "agentStart":
                    return {
                        "type": StreamEventType.AGENT_USED,
                        "data": {
                            "name": event.get("name", ""),
                            "tip": event.get("tip", ""),
                        },
                    }

        return None

    async def invoke_agent(
        self,
        agent_name: str,
        messages: list,
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Invoke agent non-streaming.

        Args:
            agent_name: Name of the agent
            messages: Conversation messages
            request_id: Optional request ID

        Returns:
            Agent result
        """
        agent = await self.get_agent(agent_name)

        data = {"messages": messages}
        if request_id:
            data["request_id"] = request_id

        return await agent.ainvoke(data)
