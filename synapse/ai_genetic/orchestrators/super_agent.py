"""
SuperAgent Orchestrator

Orchestrates tasks by delegating to specialized sub-agents.
Currently configured to work with moodboard_agent.
"""

from typing import AsyncGenerator

from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool
from langchain_core.language_models.chat_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph
from langgraph_supervisor import create_supervisor

from synapse.ai_genetic.core.base_agent import BaseAgent
from synapse.ai_genetic.orchestrators.state import AgentState
from synapse.ai_genetic.services import ModelManager


def _get_agents_registry():
    """Lazy load agents registry to avoid circular imports."""
    from synapse.ai_genetic.agents.registry import agents
    return agents


def _get_tools_registry():
    """Lazy load tools registry to avoid circular imports."""
    from synapse.ai_genetic.agents.registry import tools
    return tools


class SuperAgent(BaseAgent):
    """
    Orchestrator agent that delegates to specialized sub-agents.

    Use agent_name="super_agent" to run the orchestrator.
    Use agent_name="moodboard_agent" to run the moodboard agent directly.
    """

    name = "super_agent"
    description = "Orchestrator agent that delegates tasks to specialized sub-agents"

    def __init__(self, config: dict = None, model: BaseChatModel = None):
        self.available_agents = _get_agents_registry()

        # Get enabled agents from config, default to all available single agents
        default_agents = ["moodboard_agent", "utility_agent"]
        self.enabled_agents = (
            config.get("agents", default_agents)
            if config
            else default_agents
        )

        # Filter to only include available agents
        self.enabled_agents = [
            agent for agent in self.enabled_agents
            if agent in self.available_agents and agent != "super_agent"
        ]

        system_prompt = self._build_system_prompt()

        super().__init__(self.name, self.description, system_prompt, config)

        self.model_manager = ModelManager(**self.config_obj.config) if self.config_obj.config else None
        self.model = model
        if model is None and self.model_manager:
            self.model = self.model_manager.get_model(
                model_name=self.config_obj.get("model_name"),
                provider=self.config_obj.get("model_provider"),
            )

    def _build_system_prompt(self) -> str:
        """Build system prompt dynamically based on enabled agents."""
        base_prompt = """
You are the SuperAgent, a supervisor responsible for orchestrating tasks by delegating to specialized agents.

## Available Agents
"""

        agent_descriptions = []
        for agent_name in self.enabled_agents:
            if agent_name in self.available_agents:
                agent_info = self.available_agents[agent_name]
                desc = agent_info.get("description", "No description available")
                agent_descriptions.append(f"• **{agent_name}** - {desc}")

        if not agent_descriptions:
            agent_descriptions.append("• No agents currently available")

        agents_section = "\n".join(agent_descriptions)

        end_prompt = """

## Guidelines

- Assign work to one agent at a time
- Provide clear instructions when delegating tasks
- Summarize results after receiving agent responses
- If an agent cannot complete a task, acknowledge and suggest alternatives
"""

        return base_prompt + agents_section + end_prompt

    async def run(self, data: dict = None) -> AsyncGenerator[str, None]:
        """Run the super agent."""
        async for event in super().run(data):
            yield event

    async def list_tools(self) -> list[BaseTool]:
        """List tools available to the supervisor (none by default)."""
        return []

    async def list_agents(self):
        """Return only the enabled sub-agents."""
        agents_list = []
        for agent_name in self.enabled_agents:
            if agent_name in self.available_agents:
                agent_class = self.available_agents[agent_name]["class"]
                agent_instance = agent_class(config=self.config)
                agents_list.append(await agent_instance.get_agent())
        return agents_list

    async def create_agent(self):
        """Create the supervisor agent."""
        self.agent = create_supervisor(
            model=self.model,
            supervisor_name=self.name,
            tools=await self.list_tools(),
            agents=await self.list_agents(),
            prompt=SystemMessage(self.system_prompt),
            state_schema=AgentState,
            output_mode="full_history",
            add_handoff_back_messages=False,
        ).compile(
            checkpointer=self.config.get("checkpointer", None),
            store=self.config.get("store", None),
        )
        return self

    async def get_agent(self) -> CompiledStateGraph:
        """Get the compiled agent graph."""
        if self.agent is None:
            await self.create_agent()
        return self.agent

    async def get_tools_dict(self) -> dict:
        """Get tools from registry for response handling."""
        return _get_tools_registry().copy()

    async def get_agents_dict(self) -> dict:
        """Get agents from registry for response handling."""
        return {
            name: info for name, info in _get_agents_registry().items()
            if name != "super_agent"
        }
