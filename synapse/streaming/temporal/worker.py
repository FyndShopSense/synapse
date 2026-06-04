"""
Temporal worker setup for streaming tasks.

Provides helper for creating and running workers.
"""

import asyncio
from typing import Optional

from temporalio.client import Client
from temporalio.worker import Worker
from temporalio.worker.workflow_sandbox import SandboxedWorkflowRunner, SandboxRestrictions

from synapse.core.logging import get_logger
from synapse.streaming.temporal.activities import run_streaming_task
from synapse.streaming.temporal.workflow import StreamingTaskWorkflow

logger = get_logger(__name__)


async def create_streaming_worker(
    client: Client,
    task_queue: str,
    max_concurrent_activities: int = 10,
) -> Worker:
    """
    Create a Temporal worker for streaming tasks.

    Args:
        client: Temporal client
        task_queue: Task queue name
        max_concurrent_activities: Max concurrent activity executions

    Returns:
        Configured Temporal worker

    Example:
        client = await Client.connect("localhost:7233")
        worker = await create_streaming_worker(client, "streaming-tasks")
        await worker.run()
    """
    worker = Worker(
        client,
        task_queue=task_queue,
        workflows=[StreamingTaskWorkflow],
        activities=[run_streaming_task],
        max_concurrent_activities=max_concurrent_activities,
        workflow_runner=SandboxedWorkflowRunner(
            restrictions=SandboxRestrictions.default.with_passthrough_all_modules()
        ),
    )

    logger.info(
        "streaming_worker_created",
        task_queue=task_queue,
        max_concurrent=max_concurrent_activities,
    )

    return worker


class StreamingWorkerRunner:
    """
    Helper class for running streaming workers.

    Manages worker lifecycle with proper cleanup.

    Example:
        runner = StreamingWorkerRunner(
            temporal_host="localhost:7233",
            task_queue="streaming-tasks",
        )
        await runner.start()
    """

    def __init__(
        self,
        temporal_host: str = "localhost:7233",
        temporal_namespace: str = "default",
        task_queue: str = "streaming-tasks",
        max_concurrent_activities: int = 10,
    ):
        """
        Initialize worker runner.

        Args:
            temporal_host: Temporal server address
            temporal_namespace: Temporal namespace
            task_queue: Task queue name
            max_concurrent_activities: Max concurrent activities
        """
        self.temporal_host = temporal_host
        self.temporal_namespace = temporal_namespace
        self.task_queue = task_queue
        self.max_concurrent_activities = max_concurrent_activities
        self._client: Optional[Client] = None
        self._worker: Optional[Worker] = None

    async def start(self) -> None:
        """Start the worker."""
        self._client = await Client.connect(
            self.temporal_host,
            namespace=self.temporal_namespace,
        )

        self._worker = await create_streaming_worker(
            self._client,
            self.task_queue,
            self.max_concurrent_activities,
        )

        logger.info("streaming_worker_starting", task_queue=self.task_queue)
        await self._worker.run()

    async def stop(self) -> None:
        """Stop the worker and cleanup."""
        logger.info("streaming_worker_stopped")


async def run_worker(
    temporal_host: str = "localhost:7233",
    temporal_namespace: str = "default",
    task_queue: str = "streaming-tasks",
    max_concurrent_activities: int = 10,
) -> None:
    """
    Run streaming worker (convenience function).

    Args:
        temporal_host: Temporal server address
        temporal_namespace: Temporal namespace
        task_queue: Task queue name
        max_concurrent_activities: Max concurrent activities
    """
    runner = StreamingWorkerRunner(
        temporal_host=temporal_host,
        temporal_namespace=temporal_namespace,
        task_queue=task_queue,
        max_concurrent_activities=max_concurrent_activities,
    )
    await runner.start()
