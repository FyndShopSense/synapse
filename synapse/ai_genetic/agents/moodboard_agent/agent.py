"""Moodboard Chat Agent

AI agent for generating moodboard images based on user prompts.
Built on LangGraph (create_react_agent), following the synapse ai_genetic pattern.
"""

import datetime
from typing import Any, Dict, List, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool
from langgraph.prebuilt import create_react_agent

from synapse.ai_genetic import ModelManager
from synapse.ai_genetic.core.base_agent import BaseAgent
from synapse.ai_genetic.agents.moodboard_agent.system_prompt import MOODBOARD_SYSTEM_PROMPT
from synapse.ai_genetic.agents.moodboard_agent.tools.moodboard_tools import (
    create_generate_moodboard_tool,
    create_edit_moodboard_tool,
)
from synapse.ai_genetic.agents.moodboard_agent.registry import tools as tools_registry


class MoodboardAgent(BaseAgent):
    """Agent for generating and editing moodboard images.

    This agent uses VertexAI's Gemini model to generate moodboard collages
    based on user descriptions and reference images.

    Attributes:
        name: Agent identifier.
        description: Human-readable description of the agent's purpose.
        thread_meta: Session state for tracking generated images.
    """

    name = "moodboard_agent"
    description = (
        "An agent that generates and edits moodboard images based on user descriptions. "
        "Creates visual collages for fashion, design, and creative projects."
    )

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        model: Optional[BaseChatModel] = None,
        thread_meta: Optional[Dict[str, Any]] = None,
    ):
        """Initialize the MoodboardAgent.

        Args:
            config: Configuration dict containing:
                - model_name: LLM model to use (default: gpt-4o)
                - gcp_project_id: GCP project for VertexAI
                - vertex_ai_location: GCP region
                - vertex_ai_service_account: Optional service account credentials
                - file_uploader: Optional file uploader instance
            model: Optional pre-configured chat model.
            thread_meta: Session state dict for tracking generated images.
                Expected keys:
                - images: List of reference image URLs
                - generated_images: List of {url, prompt} dicts for generated images
        """
        self.thread_meta = thread_meta or {}

        system_prompt = self._build_system_prompt()

        super().__init__(
            self.name,
            self.description,
            system_prompt,
            config,
        )

        self.model_manager = ModelManager(**config) if config else None
        self.model = model
        if model is None and self.model_manager:
            self.model = self.model_manager.get_model(
                model_name=self.config.get("model_name", "gpt-4o"),
                provider=self.config.get("model_provider"),
            )

    def _build_system_prompt(self) -> str:
        """Build system prompt with dynamic context based on conversation progress."""
        generated_images = self.thread_meta.get("generated_images", [])

        dynamic_parts = []
        dynamic_parts.append(f"Today's date: {datetime.datetime.now().strftime('%Y-%m-%d')}")

        if generated_images:
            dynamic_parts.append(f"Images generated in this session: {len(generated_images)}")
            last_image = generated_images[-1]
            if url := last_image.get("url"):
                dynamic_parts.append(f"Last generated: {url}")

        dynamic_context = "\n".join(dynamic_parts) if dynamic_parts else "New session"

        return MOODBOARD_SYSTEM_PROMPT.format(dynamic_context=dynamic_context)

    async def list_tools(self) -> List[BaseTool]:
        """List tools available to this agent.

        Returns:
            List containing generate and edit moodboard tools, plus MCP tools.
        """
        tools = []

        # Core moodboard tools
        generate_tool = await create_generate_moodboard_tool(
            config=self.config,
            thread_meta=self.thread_meta,
        )
        edit_tool = await create_edit_moodboard_tool(
            config=self.config,
            thread_meta=self.thread_meta,
        )
        tools.extend([generate_tool, edit_tool])

        # MCP tools (if configured)
        mcp_tools = await self.get_mcp_tools()
        tools.extend(mcp_tools)

        return tools

    async def get_tools_dict(self) -> Dict[str, Any]:
        """Get tools as a dictionary for response handling.

        Returns:
            Tool registry with response formats for streaming UI.
        """
        return tools_registry

    async def create_agent(self) -> "MoodboardAgent":
        """Create and configure the underlying LangGraph agent.

        Returns:
            Self for chaining.
        """
        tools = await self.list_tools()

        self.agent = create_react_agent(
            model=self.model,
            name=self.name,
            prompt=SystemMessage(self.system_prompt),
            tools=tools,
        ).with_config({"tags": [self.name]})

        return self

    def update_thread_meta(self, thread_meta: Dict[str, Any]) -> None:
        """Update thread metadata and refresh system prompt.

        Args:
            thread_meta: New thread metadata dict.
        """
        self.thread_meta = thread_meta
        self.system_prompt = self._build_system_prompt()
