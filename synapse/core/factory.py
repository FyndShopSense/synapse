"""
Factory for creating Synapse components.

Provides a unified way to create all Synapse services from configuration.
"""

from typing import Any, Dict, Optional, Type

from synapse.core.config import SynapseConfig
from synapse.core.database import ConnectionHandler
from synapse.core.logging import get_logger

logger = get_logger(__name__)


class SynapseFactory:
    """
    Factory for creating Synapse components from configuration.

    Provides a plug-and-play interface for external services.

    Example:
        # Create from config dict
        factory = SynapseFactory({
            "database_url": "postgresql+asyncpg://...",
            "redis_url": "redis://localhost:6379",
            "temporal_host": "localhost:7233",
        })

        # Or from environment variables
        factory = SynapseFactory.from_env()

        # Create services
        async with factory.create_connection() as conn:
            thread_service = factory.create_thread_service(conn)

        redis = factory.create_redis_client()
        temporal = factory.create_temporal_client()
        streaming = await factory.create_streaming_service()
    """

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        synapse_config: Optional[SynapseConfig] = None,
    ):
        """
        Initialize factory.

        Args:
            config: Configuration dictionary
            synapse_config: Pre-built SynapseConfig instance
        """
        if synapse_config:
            self.config = synapse_config
        else:
            self.config = SynapseConfig(config or {})

        self._redis_client = None
        self._temporal_client = None

    @classmethod
    def from_env(cls, prefix: str = "SYNAPSE_") -> "SynapseFactory":
        """
        Create factory from environment variables.

        Args:
            prefix: Environment variable prefix

        Returns:
            SynapseFactory instance
        """
        return cls(synapse_config=SynapseConfig.from_env(prefix))

    @classmethod
    def from_config(cls, config: SynapseConfig) -> "SynapseFactory":
        """
        Create factory from existing config.

        Args:
            config: SynapseConfig instance

        Returns:
            SynapseFactory instance
        """
        return cls(synapse_config=config)

    def create_connection(self) -> ConnectionHandler:
        """
        Create database connection handler.

        Returns:
            ConnectionHandler instance

        Example:
            async with factory.create_connection() as conn:
                service = factory.create_thread_service(conn)
        """
        if not self.config.database_url:
            raise ValueError("database_url not configured")
        return ConnectionHandler(self.config)

    def create_thread_service(self, connection: ConnectionHandler):
        """
        Create thread service.

        Args:
            connection: Database connection handler

        Returns:
            ThreadService instance
        """
        from synapse.chat.services import ThreadService
        return ThreadService(connection)

    def create_redis_client(self):
        """
        Create Redis client.

        Returns:
            RedisClient instance
        """
        from synapse.streaming.redis_client import RedisClient
        return RedisClient(
            url=self.config.redis_url,
            db=self.config.redis_db,
        )

    def create_temporal_client(self):
        """
        Create Temporal client.

        Returns:
            TemporalClient instance
        """
        from synapse.streaming.temporal.client import TemporalClient
        return TemporalClient(
            host=self.config.temporal_host,
            namespace=self.config.temporal_namespace,
        )

    def create_streaming_workflow_client(self, temporal_client):
        """
        Create streaming workflow client.

        Args:
            temporal_client: TemporalClient instance

        Returns:
            StreamingWorkflowClient instance
        """
        from synapse.streaming.temporal.client import StreamingWorkflowClient
        return StreamingWorkflowClient(
            temporal_client=temporal_client,
            task_queue=self.config.temporal_task_queue,
        )

    def create_streaming_service(
        self,
        thread_service,
        redis_client,
        temporal_client,
    ):
        """
        Create streaming service.

        Args:
            thread_service: ThreadService instance
            redis_client: RedisClient instance
            temporal_client: TemporalClient instance

        Returns:
            StreamingService instance
        """
        from synapse.streaming.services import StreamingService
        return StreamingService(
            thread_service=thread_service,
            redis_client=redis_client,
            temporal_client=temporal_client,
            task_queue=self.config.temporal_task_queue,
            stream_timeout=self.config.stream_timeout,
            stream_expiry=self.config.stream_expiry,
        )

    def create_threads_helper(self, thread_service):
        """
        Create threads helper.

        Args:
            thread_service: ThreadService instance

        Returns:
            ThreadsHelper instance
        """
        from synapse.streaming.threads_helper import ThreadsHelper
        return ThreadsHelper(thread_service)

    def get_agent_config(self) -> Dict[str, Any]:
        """
        Get configuration dictionary for agents.

        Returns:
            Dict with model_name, api keys, etc.
        """
        return {
            "model_name": self.config.model_name,
            "openai_api_key": self.config.openai_api_key,
            "anthropic_api_key": self.config.anthropic_api_key,
        }

    def create_direct_streaming_service(
        self,
        thread_service,
        agent_config: Optional[Dict[str, Any]] = None,
    ):
        """
        Create direct streaming service (no Temporal/Redis required).

        This is the recommended streaming service for simple scenarios.
        Runs agents in-process without distributed orchestration.

        Args:
            thread_service: ThreadService instance
            agent_config: Optional override for agent configuration

        Returns:
            DirectStreamingService instance
        """
        from synapse.streaming.direct_streaming import DirectStreamingService
        return DirectStreamingService(
            thread_service=thread_service,
            agent_config=agent_config or self.get_agent_config(),
        )

    def create_agent_runner(
        self,
        agent_config: Optional[Dict[str, Any]] = None,
    ):
        """
        Create agent runner for direct agent execution.

        Args:
            agent_config: Optional override for agent configuration

        Returns:
            AgentRunner instance
        """
        from synapse.streaming.agent_runner import AgentRunner
        return AgentRunner(agent_config or self.get_agent_config())


class Synapse:
    """
    Main entry point for Synapse library.

    Manages connections and provides easy access to all services.
    Uses DirectStreamingService for all streaming operations.

    Example:
        # Simple usage - just database and agent config
        async with Synapse({
            "database_url": "postgresql+asyncpg://...",
            "openai_api_key": "sk-...",
        }) as synapse:
            question = QuestionSchema(
                message="Search for Python tutorials",
                product="my-app",
                agent_name="web_search_agent",
            )
            async for event in synapse.stream_chat(question, {"user_id": "123"}):
                print(event)
    """

    def __init__(
        self,
        config: Optional[Dict[str, Any]] = None,
        synapse_config: Optional[SynapseConfig] = None,
        use_distributed: bool = False,
    ):
        """
        Initialize Synapse.

        Args:
            config: Configuration dictionary
            synapse_config: Pre-built SynapseConfig instance
            use_distributed: Deprecated, ignored. Always uses DirectStreamingService.
        """
        self.factory = SynapseFactory(config, synapse_config)
        self.config = self.factory.config
        # use_distributed is deprecated - always use direct streaming
        self.use_distributed = False

        self._connection: Optional[ConnectionHandler] = None
        self._thread_service = None
        self._direct_streaming_service = None

    @classmethod
    def from_env(
        cls,
        prefix: str = "SYNAPSE_",
        use_distributed: bool = False,
    ) -> "Synapse":
        """Create Synapse from environment variables."""
        return cls(
            synapse_config=SynapseConfig.from_env(prefix),
        )

    async def connect(self) -> "Synapse":
        """
        Connect to all services.

        Returns:
            Self for chaining
        """
        if not self.config.database_url:
            raise ValueError("database_url is required")

        self._connection = self.factory.create_connection()
        await self._connection.__aenter__()
        self._thread_service = self.factory.create_thread_service(self._connection)
        self._direct_streaming_service = self.factory.create_direct_streaming_service(
            self._thread_service,
        )

        logger.info("synapse_connected")
        return self

    async def disconnect(self) -> None:
        """Disconnect from all services."""
        if self._connection:
            await self._connection.__aexit__(None, None, None)

        logger.info("synapse_disconnected")

    @property
    def thread_service(self):
        """Get thread service."""
        if not self._thread_service:
            raise RuntimeError("Not connected")
        return self._thread_service

    @property
    def direct_streaming_service(self):
        """Get direct streaming service."""
        if not self._direct_streaming_service:
            raise RuntimeError("Not connected")
        return self._direct_streaming_service

    async def stream_chat(self, question, user_data: Dict[str, Any]):
        """
        Stream chat response.

        Args:
            question: QuestionSchema instance
            user_data: User data dictionary

        Yields:
            SSE formatted events
        """
        async for event in self._direct_streaming_service.stream_chat(question, user_data):
            yield event

    async def invoke_chat(self, question, user_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Non-streaming chat invocation.

        Args:
            question: QuestionSchema instance
            user_data: User data dictionary

        Returns:
            Response dict with thread_id, message_id, content
        """
        return await self._direct_streaming_service.invoke_chat(question, user_data)

    def list_available_agents(self) -> Dict[str, str]:
        """
        List all available agents.

        Returns:
            Dict mapping agent name to description
        """
        from synapse.streaming.agent_runner import AgentRegistry
        return AgentRegistry.list_agents()

    async def get_threads(
        self,
        user_id: str,
        product: str,
        page: int = 1,
        page_size: int = 25,
        org_id: Optional[str] = None,
        query: Optional[str] = None,
        agent_type: Optional[str] = None,
        request_identifier: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get threads list in the target API format.

        Args:
            user_id: User ID to filter by
            product: Product name to filter by
            page: Page number (default 1)
            page_size: Items per page (default 25)
            org_id: Optional organization ID to filter by
            query: Optional search query
            agent_type: Optional agent type filter
            request_identifier: Optional identifier for the response

        Returns:
            Response dict matching target API format:
            {
                "identifier": "...",
                "success": true,
                "data": {
                    "threads": [...],
                    "pagination": {...}
                },
                "code": 200
            }
        """
        from synapse.chat.schemas import ThreadQueryParams

        query_params = ThreadQueryParams(
            product=product,
            page=page,
            page_size=page_size,
            query=query,
            agent_type=agent_type,
        )

        response = await self.thread_service.get_threads_response(
            user_id=user_id,
            query_params=query_params,
            org_id=org_id,
            request_identifier=request_identifier,
        )
        return response.model_dump()

    async def get_thread_messages(
        self,
        thread_id: str,
        request_identifier: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Get thread messages in the target API format.

        Args:
            thread_id: Thread ID to get messages for
            request_identifier: Optional identifier for the response

        Returns:
            Response dict matching target API format:
            {
                "identifier": "...",
                "success": true,
                "data": {
                    "thread_messages": [...],
                    "active_task": false
                },
                "code": 200
            }
        """
        import uuid
        response = await self.thread_service.get_thread_messages_response(
            thread_id=uuid.UUID(thread_id),
            request_identifier=request_identifier,
        )
        return response.model_dump()

    async def get_thread_history(
        self,
        thread_id: str,
    ) -> Dict[str, Any]:
        """
        Get conversation history for a thread.

        Alias for get_thread_messages for backward compatibility.

        Args:
            thread_id: Thread ID

        Returns:
            Response dict with thread_messages
        """
        return await self.get_thread_messages(thread_id)

    async def __aenter__(self) -> "Synapse":
        """Async context manager entry."""
        return await self.connect()

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.disconnect()
