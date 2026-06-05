"""
Temporal workflow for streaming tasks.

Orchestrates agent execution with streaming to Redis.
"""

from datetime import timedelta
from typing import Any, Dict

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from synapse.streaming.schemas import StreamingTaskInput


@workflow.defn
class StreamingTaskWorkflow:
    """
    Workflow for executing streaming agent tasks.

    Orchestrates:
    1. Running the agent with streaming to Redis
    2. Creating assistant message on completion
    """

    @workflow.run
    async def run(self, task_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the streaming task workflow.

        Args:
            task_data: Dictionary containing all task parameters:
                - task_id: Unique task identifier
                - query: User's query message
                - user_data_dict: User data dictionary
                - product: Product type
                - thread_id: Thread UUID (as string)
                - user_message_id: User message UUID (as string)
                - model: Model name
                - agent_name: Optional agent name
                - agent_type: Agent type (super or unified_react)
                - metadata: Optional metadata
                - openai_api_key: OpenAI API key
                - redis_url: Redis connection URL
                - database_url: Database connection URL

        Returns:
            Dict with task completion status
        """
        streaming_retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=5),
            backoff_coefficient=2,
            maximum_attempts=3,
            maximum_interval=timedelta(minutes=1),
            non_retryable_error_types=["StreamGenerationError"],
        )

        try:
            result = await workflow.execute_activity(
                activity="run_streaming_task",
                args=[
                    task_data["task_id"],
                    task_data["query"],
                    task_data["user_data_dict"],
                    task_data["product"],
                    task_data["thread_id"],
                    task_data["user_message_id"],
                    task_data["model"],
                    task_data.get("model_provider"),
                    task_data.get("direct_llm", False),
                    task_data.get("mcp_configs"),
                    task_data.get("agent_name"),
                    task_data.get("agent_type", "super"),
                    task_data.get("metadata", {}),
                    task_data.get("openai_api_key"),
                    task_data.get("anthropic_api_key"),
                    task_data.get("gcp_project_id"),
                    task_data.get("cloud_ml_region"),
                    task_data.get("redis_url"),
                    task_data.get("database_url"),
                ],
                start_to_close_timeout=timedelta(minutes=30),
                retry_policy=streaming_retry_policy,
            )

            workflow.logger.info(f"Streaming task {task_data['task_id']} completed")
            return result

        except Exception as e:
            workflow.logger.error(f"Streaming task {task_data['task_id']} failed: {str(e)}")
            raise
