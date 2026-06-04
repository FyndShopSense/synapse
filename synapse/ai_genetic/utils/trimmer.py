from langchain_core.messages import trim_messages
from typing import List, Tuple, Optional, Any, Dict, Union

from synapse.ai_genetic import ModelManager
from synapse.ai_genetic.core.logging import get_logger


class MessageTrimmer:
    """Short-term memory using langchain's trim_messages for message management."""

    def __init__(self, config: dict):
        self.model_manager = ModelManager(**config.config)
        self.max_tokens = 100000
        self.token_counter_model = self.model_manager.get_model(
            model_name="gpt-4o"
        )
        self.logger = get_logger("ai_genetic.message_trimmer")

    async def trim_messages_to_limit(
            self,
            messages: List[Any],
            max_tokens: Optional[int] = None
    ) -> List[Any]:
        """
        Trim messages using langchain's trim_messages to stay within token limits.

        Args:
            messages: List of messages to trim
            max_tokens: Maximum tokens to keep (defaults to self.max_tokens)

        Returns:
            List of trimmed messages
        """
        if not messages:
            return []

        max_tokens = max_tokens or self.max_tokens

        try:
            trimmed_messages = trim_messages(
                messages=messages,
                max_tokens=max_tokens,
                token_counter=self.token_counter_model,
                strategy="last",
                include_system=True,
                allow_partial=False
            )

            return trimmed_messages

        except Exception as e:
            self.logger.warning(f"Error in message trimming: {e}")
            return messages[-10:] if len(messages) > 10 else messages

    async def process_state_messages(self, state: Union[Dict, Any]) -> Tuple[Union[Dict, Any], List]:
        """
        Process state messages and apply trimming if needed.
        Works with both dict and AgentState types.

        Args:
            state: The agent state containing messages (dict-like or AgentState)

        Returns:
            Tuple of (original_state, trimmed_messages)
        """
        messages = state.get("messages", []) if hasattr(state, 'get') else getattr(state, 'messages', [])

        if len(messages) == 0:
            return state, []

        trimmed_messages = await self.trim_messages_to_limit(messages)

        return state, trimmed_messages
