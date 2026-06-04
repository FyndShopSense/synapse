"""
Temporal components for streaming service.

Provides Temporal workflows and activities for background streaming
with Redis streams.
"""

from synapse.streaming.temporal.client import (
    TemporalClient,
    TemporalClientProtocol,
    StreamingWorkflowClient,
)
from synapse.streaming.temporal.workflow import StreamingTaskWorkflow
from synapse.streaming.temporal.activities import run_streaming_task
from synapse.streaming.temporal.worker import (
    create_streaming_worker,
    StreamingWorkerRunner,
    run_worker,
)

__all__ = [
    "TemporalClient",
    "TemporalClientProtocol",
    "StreamingWorkflowClient",
    "StreamingTaskWorkflow",
    "run_streaming_task",
    "create_streaming_worker",
    "StreamingWorkerRunner",
    "run_worker",
]
