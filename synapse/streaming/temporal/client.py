"""
Temporal client for streaming workflows.

Provides Temporal connection and workflow client.
"""

from datetime import timedelta
from typing import Any, Dict, Optional, Protocol, runtime_checkable

from temporalio.client import Client, WorkflowHandle

from synapse.core.logging import get_logger

logger = get_logger(__name__)


@runtime_checkable
class TemporalClientProtocol(Protocol):
    """Protocol for Temporal client implementations."""

    async def connect(self) -> None:
        """Establish connection to Temporal."""
        ...

    async def disconnect(self) -> None:
        """Close Temporal connection."""
        ...

    @property
    def client(self) -> Client:
        """Get the Temporal client."""
        ...


class TemporalClient:
    """
    Temporal client wrapper.

    Manages connection to Temporal server.
    """

    def __init__(
        self,
        host: str = "localhost:7233",
        namespace: str = "default",
    ):
        """
        Initialize Temporal client.

        Args:
            host: Temporal server address
            namespace: Temporal namespace
        """
        self.host = host
        self.namespace = namespace
        self._client: Optional[Client] = None

    async def connect(self) -> None:
        """Establish connection to Temporal."""
        if self._client is None:
            self._client = await Client.connect(
                self.host,
                namespace=self.namespace,
            )
            logger.info(
                "temporal_connected",
                host=self.host,
                namespace=self.namespace,
            )

    async def disconnect(self) -> None:
        """Close Temporal connection."""
        self._client = None
        logger.info("temporal_disconnected")

    @property
    def client(self) -> Client:
        """Get the Temporal client."""
        if self._client is None:
            raise RuntimeError("Temporal client not connected")
        return self._client

    async def __aenter__(self) -> "TemporalClient":
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.disconnect()


class StreamingWorkflowClient:
    """
    Client for starting and managing streaming workflows.

    Provides high-level interface for streaming operations.
    """

    WORKFLOW_TYPE = "StreamingTaskWorkflow"
    DEFAULT_TASK_QUEUE = "streaming-tasks"
    DEFAULT_TIMEOUT_MINUTES = 30

    def __init__(
        self,
        temporal_client: TemporalClient = None,
        temporal_host: str = "localhost:7233",
        temporal_namespace: str = "default",
        task_queue: Optional[str] = None,
        timeout_minutes: int = DEFAULT_TIMEOUT_MINUTES,
    ):
        """
        Initialize streaming workflow client.

        Args:
            temporal_client: Optional pre-connected TemporalClient
            temporal_host: Temporal server host (used if temporal_client not provided)
            temporal_namespace: Temporal namespace
            task_queue: Task queue name
            timeout_minutes: Workflow execution timeout in minutes
        """
        self._temporal_client = temporal_client
        self._temporal_host = temporal_host
        self._temporal_namespace = temporal_namespace
        self.task_queue = task_queue or self.DEFAULT_TASK_QUEUE
        self.timeout_minutes = timeout_minutes
        self._client: Optional[Client] = None

    async def _get_client(self) -> Client:
        """Get or create Temporal client."""
        if self._temporal_client:
            return self._temporal_client.client
        if self._client is None:
            self._client = await Client.connect(
                self._temporal_host,
                namespace=self._temporal_namespace,
            )
        return self._client

    async def start_streaming_workflow(
        self,
        task_id: str,
        query: str,
        user_data_dict: dict,
        product: str,
        thread_id: str,
        user_message_id: str,
        model: str,
        model_provider: str = None,
        direct_llm: bool = False,
        mcp_configs: dict = None,
        agent_name: str = None,
        agent_type: str = "super",
        metadata: dict = None,
        openai_api_key: str = None,
        anthropic_api_key: str = None,
        gcp_project_id: str = None,
        cloud_ml_region: str = None,
        redis_url: str = None,
        database_url: str = None,
    ) -> str:
        """
        Start a streaming task workflow.

        Args:
            task_id: Unique task identifier
            query: User's query message
            user_data_dict: User data dictionary
            product: Product type
            thread_id: Thread UUID (as string)
            user_message_id: User message UUID (as string)
            model: Model name
            model_provider: Model provider ("openai", "anthropic", "anthropic-vertex")
            direct_llm: If True, call LLM directly without agent
            mcp_configs: MCP server configs for langchain_mcp_adapters
            agent_name: Optional agent name
            agent_type: Agent type (super or unified_react)
            metadata: Optional metadata
            openai_api_key: OpenAI API key
            anthropic_api_key: Anthropic API key
            gcp_project_id: GCP project ID for Vertex AI
            cloud_ml_region: Cloud ML region for Vertex AI
            redis_url: Redis connection URL
            database_url: Database connection URL

        Returns:
            Workflow ID
        """
        client = await self._get_client()
        workflow_id = f"streaming-task-{task_id}"

        task_data = {
            "task_id": task_id,
            "query": query,
            "user_data_dict": user_data_dict,
            "product": product,
            "thread_id": thread_id,
            "user_message_id": user_message_id,
            "model": model,
            "model_provider": model_provider,
            "direct_llm": direct_llm,
            "mcp_configs": mcp_configs,
            "agent_name": agent_name,
            "agent_type": agent_type,
            "metadata": metadata or {},
            "openai_api_key": openai_api_key,
            "anthropic_api_key": anthropic_api_key,
            "gcp_project_id": gcp_project_id,
            "cloud_ml_region": cloud_ml_region,
            "redis_url": redis_url,
            "database_url": database_url,
        }

        handle = await client.start_workflow(
            self.WORKFLOW_TYPE,
            task_data,
            id=workflow_id,
            task_queue=self.task_queue,
            execution_timeout=timedelta(minutes=self.timeout_minutes),
        )

        logger.info(
            "streaming_workflow_started",
            workflow_id=workflow_id,
            task_id=task_id,
            thread_id=thread_id,
        )

        return workflow_id

    async def get_workflow_handle(self, workflow_id: str) -> WorkflowHandle:
        """Get handle to a workflow."""
        client = await self._get_client()
        return client.get_workflow_handle(workflow_id)

    async def cancel_workflow(self, workflow_id: str) -> None:
        """Cancel a running workflow."""
        handle = await self.get_workflow_handle(workflow_id)
        await handle.cancel()
        logger.info("streaming_workflow_cancelled", workflow_id=workflow_id)
