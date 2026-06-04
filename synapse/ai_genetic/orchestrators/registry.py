from synapse.ai_genetic.agents.registry import agents as agents_registry
from synapse.ai_genetic.orchestrators.registry_tools import tools as tools_registry
from synapse.ai_genetic.orchestrators.super_agent import SuperAgent
from synapse.ai_genetic.orchestrators.unified_react_agent import UnifiedReactAgent

# Agents registry - only includes agent entries
agents = {}
agents.update({
    "supervisor_agent": {
        "name": SuperAgent.name,
        "description": SuperAgent.description,
        "class": SuperAgent,
        "response_format": {
            "message": {},
            "name": SuperAgent.name,
            "type": "streaming",
            "content": "",
            "tip": "",
            "detail": {}
        }
    },
    "ask_impetus": {
        "name": UnifiedReactAgent.name,
        "description": UnifiedReactAgent.description,
        "class": UnifiedReactAgent,
        "response_format": {
            "message": {},
            "name": UnifiedReactAgent.name,
            "type": "streaming",
            "content": "",
            "tip": "",
            "detail": {}
        }
    }
})
agents.update(agents_registry)


# Tools registry - uses the unified registry from registry_tools
tools = tools_registry.copy()

