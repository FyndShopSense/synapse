"""
AI Genetic Agents Registry

Registers available agents. Agents with missing dependencies are skipped gracefully.
"""

import logging

logger = logging.getLogger(__name__)

# Agents registry - populated below with available agents
agents = {}

# Tools registry - populated below with available tools
tools = {}


def _safe_import_agent(name, module_path, class_name, tools_module=None, tools_name=None):
    """Safely import an agent and its tools, skipping if dependencies are missing."""
    try:
        import importlib
        module = importlib.import_module(module_path)
        agent_class = getattr(module, class_name)

        agents[name] = {
            "name": agent_class.name,
            "description": agent_class.description,
            "class": agent_class,
            "response_format": {
                "message": {},
                "name": agent_class.name,
                "type": "agentStart",
                "tip": "",
                "detail": {}
            }
        }

        if tools_module and tools_name:
            try:
                t_module = importlib.import_module(tools_module)
                t = getattr(t_module, tools_name)
                tools.update(t)
            except Exception as e:
                logger.debug(f"Could not load tools for {name}: {e}")

        logger.debug(f"Loaded agent: {name}")
        return True

    except ImportError as e:
        logger.debug(f"Skipping agent {name}: missing dependency - {e}")
        return False
    except Exception as e:
        logger.warning(f"Failed to load agent {name}: {e}")
        return False


# Register moodboard agent - uses VertexAI for image generation
_safe_import_agent(
    "moodboard_agent",
    "synapse.ai_genetic.agents.moodboard_agent.agent",
    "MoodboardAgent",
    "synapse.ai_genetic.agents.moodboard_agent.registry",
    "tools"
)

# Register utility agent - simple tools for testing (calculator, weather)
_safe_import_agent(
    "utility_agent",
    "synapse.ai_genetic.agents.utility_agent.agent",
    "UtilityAgent",
    "synapse.ai_genetic.agents.utility_agent.registry",
    "tools"
)

# Register super_agent orchestrator - delegates to sub-agents
_safe_import_agent(
    "super_agent",
    "synapse.ai_genetic.orchestrators.super_agent",
    "SuperAgent",
)
