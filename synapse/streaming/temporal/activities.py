"""
Temporal activities for streaming tasks.

Supports two agent types:
- Orchestrator agents: loaded directly to avoid circular imports
- Single agents: loaded via AgentRegistry
"""

import json
from typing import Any, Dict, Optional, Type

from temporalio import activity

from synapse.core.logging import get_logger
from synapse.core.exceptions import (
    AgentNotFoundError,
    OrchestratorNotFoundError,
    AgentExecutionError,
    wrap_llm_error,
    SynapseError,
)
from synapse.streaming.schemas import STREAM_TOKEN

logger = get_logger(__name__)

# Orchestrator mapping: agent_name/agent_type -> (module_path, class_name)
# These are loaded directly to avoid circular imports with the registry
ORCHESTRATORS = {
    # By agent_name
    "super_agent": ("synapse.ai_genetic.orchestrators.super_agent", "SuperAgent"),
    "supervisor_agent": ("synapse.ai_genetic.orchestrators.super_agent", "SuperAgent"),
    "unified_react_agent": ("synapse.ai_genetic.orchestrators.unified_react_agent", "UnifiedReactAgent"),
    "ask_impetus": ("synapse.ai_genetic.orchestrators.unified_react_agent", "UnifiedReactAgent"),
    # By agent_type
    "super": ("synapse.ai_genetic.orchestrators.super_agent", "SuperAgent"),
    "supervisor": ("synapse.ai_genetic.orchestrators.super_agent", "SuperAgent"),
    "unified_react": ("synapse.ai_genetic.orchestrators.unified_react_agent", "UnifiedReactAgent"),
    "orchestrator": ("synapse.ai_genetic.orchestrators.super_agent", "SuperAgent"),
}


def _load_orchestrator(name: str) -> Optional[Type]:
    """
    Load orchestrator class directly by name.

    Returns None if not an orchestrator. Raises if the name is a known
    orchestrator but the module/class cannot be imported.
    """
    if name not in ORCHESTRATORS:
        logger.debug(f"'{name}' not in ORCHESTRATORS, available: {list(ORCHESTRATORS.keys())}")
        return None

    module_path, class_name = ORCHESTRATORS[name]

    try:
        import importlib
        module = importlib.import_module(module_path)
        cls = getattr(module, class_name)
        logger.info(f"Loaded orchestrator {class_name} from {module_path}")
        return cls
    except Exception as e:
        import traceback
        message = (
            f"Failed to load orchestrator '{name}' from {module_path}.{class_name}: {e}"
        )
        logger.error(f"{message}\nTraceback: {traceback.format_exc()}")
        raise RuntimeError(message) from e


@activity.defn(name="run_streaming_task")
async def run_streaming_task(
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
) -> Dict[str, Any]:
    """
    Execute streaming task activity.

    Modes:
    - direct_llm=True: Call LLM directly without agent orchestration
    - direct_llm=False: Use agent (orchestrator or single agent)

    Agent selection based on agent_type:
    - "super"/"supervisor"/"orchestrator": Uses SuperAgent directly (avoids circular imports)
    - Other types: Uses AgentRegistry to find single agents

    Args:
        task_id: Unique task identifier
        query: User's query message
        user_data_dict: User data dictionary
        product: Product type
        thread_id: Thread UUID (as string)
        user_message_id: User message UUID (as string)
        model: Model name (e.g., "gpt-4o")
        model_provider: Model provider ("openai", "anthropic", "anthropic-vertex")
        direct_llm: If True, call LLM directly without agent
        mcp_configs: MCP server configs for langchain_mcp_adapters
        agent_name: Optional specific agent name (overrides agent_type)
        agent_type: Agent type - "super" for orchestrator, others for single agents
        metadata: Optional metadata dict
        openai_api_key: OpenAI API key
        anthropic_api_key: Anthropic API key
        gcp_project_id: GCP project ID for Vertex AI
        cloud_ml_region: Cloud ML region for Vertex AI
        redis_url: Redis connection URL
        database_url: Database connection URL

    Returns:
        Dict with task completion status
    """
    import uuid
    import redis.asyncio as redis

    from synapse.streaming.utils import AssistantMessageBuffer
    from synapse.streaming.schemas import StreamEvent, StreamEventType
    from synapse.chat.models import SynapseTaskStatus as TaskStatus

    # Determine which orchestrator/agent to use (only if not direct_llm)
    orchestrator_class = None
    if not direct_llm:
        lookup_key = agent_name or agent_type
        orchestrator_class = _load_orchestrator(lookup_key)

    logger.info(
        f"Starting activity for task {task_id}",
        direct_llm=direct_llm,
        agent_type=agent_type,
        agent_name=agent_name,
        is_orchestrator=orchestrator_class is not None,
    )

    redis_client = redis.from_url(redis_url, decode_responses=False)
    redis_stream_key = f"stream:task:{task_id}"
    message_buffer = AssistantMessageBuffer()

    try:
        # Set task status to pending
        await redis_client.set(f"task_status:{task_id}", TaskStatus.PENDING.value)

        # Build config with all model provider credentials
        model_config = {
            "model_name": model,
            "model_provider": model_provider,
            "openai_api_key": openai_api_key,
            "anthropic_api_key": anthropic_api_key,
            "gcp_project_id": gcp_project_id,
            "cloud_ml_region": cloud_ml_region,
        }

        # Prepare messages
        messages = [{"role": "user", "content": query}]
        chunk_count = 0

        if direct_llm:
            # Direct LLM mode - call model directly without agent
            logger.info(f"Using direct LLM mode for task {task_id}")

            from synapse.ai_genetic.services import ModelManager
            from langchain_core.messages import HumanMessage

            manager = ModelManager(**model_config)
            llm = manager.get_model(model, provider=model_provider)

            # Stream directly from LLM
            full_content = ""
            async for chunk in llm.astream([HumanMessage(content=query)]):
                if hasattr(chunk, 'content') and chunk.content:
                    content = chunk.content
                    full_content += content

                    # Format as supervisor_streaming event (no agent tag in direct_llm mode)
                    event_json = {
                        "message": {},
                        "name": "direct_llm",
                        "type": StreamEventType.SUPERVISOR_STREAMING.value,
                        "content": content,
                        "detail": {},
                    }
                    message_buffer.process_event(event_json)

                    formatted_chunk = f"{STREAM_TOKEN}: {json.dumps(event_json)}"
                    await redis_client.xadd(
                        redis_stream_key,
                        fields={"chunk": formatted_chunk},
                        maxlen=10000,
                    )
                    chunk_count += 1

            # Store full content for message creation
            message_buffer.full_content = full_content

        elif orchestrator_class:
            # Build full agent config
            agent_config = {
                **model_config,
                "stream_config": {
                    "configurable": {
                        "thread_id": thread_id,
                        "user_id": user_data_dict.get("user_id"),
                    },
                    "recursion_limit": 40,
                },
                "request_id": task_id,
                "mcp_configs": mcp_configs,
            }
            # Use orchestrator directly (avoids circular import issues)
            logger.info(f"Using orchestrator {orchestrator_class.__name__} for task {task_id}")

            agent = orchestrator_class(config=agent_config)
            await agent.create_agent()

            async for event in agent.run({"messages": messages}):
                event_json = event if isinstance(event, dict) else json.loads(event)
                message_buffer.process_event(event_json)

                event_str = json.dumps(event_json) if isinstance(event_json, dict) else event
                formatted_chunk = f"{STREAM_TOKEN}: {event_str}"
                await redis_client.xadd(
                    redis_stream_key,
                    fields={"chunk": formatted_chunk},
                    maxlen=10000,
                )
                chunk_count += 1
        else:
            # Use AgentRegistry for single agents
            from synapse.streaming.agent_runner import AgentRunner, AgentRegistry

            # Build full agent config
            agent_config = {
                **model_config,
                "stream_config": {
                    "configurable": {
                        "thread_id": thread_id,
                        "user_id": user_data_dict.get("user_id"),
                    },
                    "recursion_limit": 40,
                },
                "request_id": task_id,
                "mcp_configs": mcp_configs,
            }

            # Load registry (single agents only, no orchestrators)
            AgentRegistry._ai_genetic_registry = None
            AgentRegistry._ai_genetic_available = None
            AgentRegistry.ensure_loaded()

            # Determine agent name
            actual_agent_name = agent_name
            if not actual_agent_name:
                agent_type_mapping = {
                    "unified_react": "utility_agent",
                    "conversational": "utility_agent",
                    "analytics": "utility_agent",
                }
                actual_agent_name = agent_type_mapping.get(agent_type, "utility_agent")

            logger.info(f"Using single agent '{actual_agent_name}' for task {task_id}")

            runner = AgentRunner(config=agent_config)

            async for event in runner.run_agent(actual_agent_name, messages):
                event_json = event if isinstance(event, dict) else json.loads(event)
                message_buffer.process_event(event_json)

                event_str = json.dumps(event_json) if isinstance(event_json, dict) else event
                formatted_chunk = f"{STREAM_TOKEN}: {event_str}"
                await redis_client.xadd(
                    redis_stream_key,
                    fields={"chunk": formatted_chunk},
                    maxlen=10000,
                )
                chunk_count += 1

        # Push consolidated data event
        consolidated_data_event = {
            "type": StreamEventType.CONSOLIDATED_DATA.value,
            "content": message_buffer.consolidated_data,
        }
        formatted_consolidated_event = f"{STREAM_TOKEN}: {json.dumps(consolidated_data_event)}"
        await redis_client.xadd(
            redis_stream_key,
            fields={"chunk": formatted_consolidated_event},
            maxlen=10000,
        )

        logger.info(f"Task {task_id} completed streaming {chunk_count} chunks")

        # Create assistant message with buffer content
        try:
            from synapse.core.database import ConnectionHandler
            from synapse.core.config import SynapseConfig
            from synapse.chat.services import ThreadService
            from synapse.chat.schemas import CreateMessageRequest

            config = SynapseConfig({"database_url": database_url})
            async with ConnectionHandler(config) as conn:
                thread_service = ThreadService(conn)

                create_message_request = CreateMessageRequest(
                    role="assistant",
                    content=message_buffer.get_json_content(),
                    product=product,
                    thread_uuid=uuid.UUID(thread_id),
                    parent_message_id=uuid.UUID(user_message_id),
                )

                assistant_message = await thread_service.create_thread_message(
                    create_message_request=create_message_request,
                    user_id=str(user_data_dict.get("user_id")) if user_data_dict.get("user_id") else None,
                )

                logger.info(
                    "Assistant message created",
                    message_id=str(assistant_message.id),
                    thread_id=thread_id,
                )

                # Push AI_MESSAGE_CREATED event
                ai_message_event = {
                    "type": StreamEventType.AI_MESSAGE_CREATED.value,
                    "content": str(assistant_message.id),
                }
                formatted_ai_event = f"{STREAM_TOKEN}: {json.dumps(ai_message_event)}"
                await redis_client.xadd(
                    redis_stream_key,
                    fields={"chunk": formatted_ai_event},
                    maxlen=10000,
                )

        except Exception as e:
            logger.error("Failed to create assistant message", error=str(e))

        # Push stream_end event
        stream_end_event = {
            "type": StreamEventType.STREAM_END.value,
            "content": "",
        }
        formatted_end_event = f"{STREAM_TOKEN}: {json.dumps(stream_end_event)}"
        await redis_client.xadd(
            redis_stream_key,
            fields={"chunk": formatted_end_event},
            maxlen=10000,
        )

        # Update task status in Redis
        await redis_client.set(f"task_status:{task_id}", TaskStatus.COMPLETED.value)

        # Update task status in database
        try:
            from synapse.chat.dao import TaskDAO
            config = SynapseConfig({"database_url": database_url})
            async with ConnectionHandler(config) as conn:
                task_dao = TaskDAO(session=conn.session)
                await task_dao.update_task_status(uuid.UUID(task_id), TaskStatus.COMPLETED)
        except Exception as db_err:
            logger.error(f"Failed to update task status in DB: {db_err}")

        logger.info(f"Task {task_id} marked as COMPLETED")

        return {
            "task_id": task_id,
            "status": TaskStatus.COMPLETED.value,
            "chunk_count": chunk_count,
        }

    except Exception as e:
        logger.error(f"Error in run_streaming_task for task {task_id}: {str(e)}")

        # Update task status to failed in Redis
        try:
            await redis_client.set(f"task_status:{task_id}", TaskStatus.FAILED.value)
        except Exception:
            pass

        # Update task status to failed in database
        try:
            from synapse.chat.dao import TaskDAO
            config = SynapseConfig({"database_url": database_url})
            async with ConnectionHandler(config) as conn:
                task_dao = TaskDAO(session=conn.session)
                await task_dao.update_task_status(uuid.UUID(task_id), TaskStatus.FAILED)
        except Exception:
            pass

        # Push error event
        try:
            # Use SynapseError format if available
            if isinstance(e, SynapseError):
                error_event = {
                    "type": StreamEventType.ERROR.value,
                    "name": e.code.value,
                    "content": e.message,
                    "details": e.details,
                }
            else:
                # Try to wrap LLM errors
                wrapped = wrap_llm_error(e, model_name=model, provider=model_provider or "unknown")
                error_event = {
                    "type": StreamEventType.ERROR.value,
                    "name": wrapped.code.value,
                    "content": wrapped.message,
                    "details": wrapped.details,
                }
            formatted_error = f"{STREAM_TOKEN}: {json.dumps(error_event)}"
            await redis_client.xadd(
                redis_stream_key,
                fields={"chunk": formatted_error},
                maxlen=10000,
            )

            # Push stream_end
            stream_end_event = {
                "type": StreamEventType.STREAM_END.value,
                "content": "",
            }
            formatted_end = f"{STREAM_TOKEN}: {json.dumps(stream_end_event)}"
            await redis_client.xadd(
                redis_stream_key,
                fields={"chunk": formatted_end},
                maxlen=10000,
            )
        except Exception:
            pass

        raise

    finally:
        # Set expiration on Redis keys
        timeout_seconds = 300
        try:
            await redis_client.expire(f"task_status:{task_id}", timeout_seconds)
            await redis_client.expire(redis_stream_key, timeout_seconds)
        except Exception:
            pass

        # Close Redis connection
        try:
            await redis_client.aclose()
        except Exception:
            pass
