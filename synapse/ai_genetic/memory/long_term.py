from langmem import create_memory_store_manager

from synapse.ai_genetic import ModelManager
from synapse.ai_genetic.core.logging import get_logger
from synapse.ai_genetic.memory.memory_instructions import MEMORY_INSTRUCTIONS

logger = get_logger(__name__)

class MemoryManager:

    def __init__(self, config: dict):
        self.config = config
        self.preference_manager = create_memory_store_manager(
            ModelManager(**self.config).get_model(self.config.get("model", "gpt-5.1")),
            namespace=('chat', '{user_id}', 'memory'),
            enable_inserts=True,
            enable_deletes=True,
            instructions=MEMORY_INSTRUCTIONS
        )

    async def modify_memories_if_required(self, message):
        try:
            user_id = self.config.get("knowledge_base_config", {}).get("user_id", None)
            if user_id:
                await self.preference_manager.ainvoke(
                    {"messages": [message], "max_steps": 1},
                    config={"configurable": {"user_id": user_id}}
                )
        except Exception as e:
            logger.info(f"Error while creating memories: {str(e)}")
