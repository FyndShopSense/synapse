"""
Agent registry for Synapse library.

Provides registration and retrieval of agents with response formats.
"""

from typing import Any, Callable, Dict, List, Optional, Type, Union

from synapse.agents.base import BaseAgent


class AgentRegistry:
    """
    Registry for managing agents.

    Stores agent classes with their response formats for streaming.
    """

    def __init__(self):
        """Initialize AgentRegistry."""
        self._agents: Dict[str, Dict[str, Any]] = {}

    def register(
        self,
        agent_class: Type[BaseAgent],
        name: Optional[str] = None,
        description: Optional[str] = None,
        response_format: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Register an agent class.

        Args:
            agent_class: Agent class to register
            name: Agent name (overrides class attribute)
            description: Agent description (overrides class attribute)
            response_format: Response format for streaming
        """
        agent_name = name or agent_class.name
        agent_desc = description or agent_class.description

        default_response_format = {
            "message": {},
            "name": agent_name,
            "type": "agentStart",
            "tip": "",
            "detail": {},
        }

        self._agents[agent_name] = {
            "name": agent_name,
            "description": agent_desc,
            "class": agent_class,
            "response_format": response_format or default_response_format,
        }

    def get(self, name: str) -> Optional[Dict[str, Any]]:
        """
        Get an agent entry by name.

        Args:
            name: Agent name

        Returns:
            Agent entry dictionary or None
        """
        return self._agents.get(name)

    def get_class(self, name: str) -> Optional[Type[BaseAgent]]:
        """
        Get an agent class by name.

        Args:
            name: Agent name

        Returns:
            Agent class or None
        """
        entry = self._agents.get(name)
        return entry["class"] if entry else None

    def create_instance(
        self,
        name: str,
        config: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> Optional[BaseAgent]:
        """
        Create an agent instance by name.

        Args:
            name: Agent name
            config: Configuration dictionary
            **kwargs: Additional arguments for agent constructor

        Returns:
            Agent instance or None
        """
        agent_class = self.get_class(name)
        if agent_class:
            return agent_class(config=config, **kwargs)
        return None

    def get_response_format(self, name: str) -> Dict[str, Any]:
        """
        Get response format for an agent.

        Args:
            name: Agent name

        Returns:
            Response format dictionary
        """
        entry = self._agents.get(name)
        return entry.get("response_format", {}) if entry else {}

    def list_agents(self) -> List[str]:
        """
        List all registered agent names.

        Returns:
            List of agent names
        """
        return list(self._agents.keys())

    def get_all(self) -> Dict[str, Dict[str, Any]]:
        """
        Get all registered agents.

        Returns:
            Dictionary of all agent entries
        """
        return self._agents.copy()

    def clear(self) -> None:
        """Clear all registered agents."""
        self._agents.clear()

    def __contains__(self, name: str) -> bool:
        """Check if an agent is registered."""
        return name in self._agents

    def __len__(self) -> int:
        """Get number of registered agents."""
        return len(self._agents)


_global_registry = AgentRegistry()


def register_agent(
    agent_class: Optional[Type[BaseAgent]] = None,
    name: Optional[str] = None,
    description: Optional[str] = None,
    response_format: Optional[Dict[str, Any]] = None,
) -> Union[Callable, None]:
    """
    Register an agent in the global registry.

    Can be used as a decorator or called directly.

    Args:
        agent_class: Agent class to register
        name: Agent name
        description: Agent description
        response_format: Response format

    Returns:
        Decorator if used without arguments, None otherwise

    Examples:
        # As decorator
        @register_agent(name="my_agent")
        class MyAgent(BaseAgent):
            pass

        # Direct registration
        register_agent(MyAgent)
    """
    def decorator(cls: Type[BaseAgent]) -> Type[BaseAgent]:
        _global_registry.register(
            agent_class=cls,
            name=name,
            description=description,
            response_format=response_format,
        )
        return cls

    if agent_class is not None:
        return decorator(agent_class)

    return decorator


def get_agent(name: str) -> Optional[Type[BaseAgent]]:
    """
    Get an agent class from the global registry.

    Args:
        name: Agent name

    Returns:
        Agent class or None
    """
    return _global_registry.get_class(name)


def get_agent_registry() -> AgentRegistry:
    """
    Get the global agent registry.

    Returns:
        Global AgentRegistry instance
    """
    return _global_registry


def create_agent_response_format(
    name: str,
    description: Optional[str] = None,
    tip: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Create a response format for an agent.

    Args:
        name: Agent name
        description: Agent description
        tip: Tip to display during agent execution

    Returns:
        Response format dictionary
    """
    return {
        "message": {},
        "name": name,
        "type": "agentStart",
        "tip": tip or "",
        "detail": {},
    }
