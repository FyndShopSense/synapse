# Background Streaming (Temporal + Redis)

Background streaming uses Temporal workflows for reliable execution and Redis Streams for real-time delivery. This approach is designed for production deployments with high availability requirements.

## When to Use

- Production deployments
- High traffic applications
- When you need horizontal scaling
- Long-running agent tasks
- Client reconnection support required

## Architecture

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────┐
│   Client    │────▶│  Your API        │────▶│   Redis     │
│  (Browser)  │◀────│  (FastAPI)       │◀────│  Streams    │
└─────────────┘     └──────────────────┘     └─────────────┘
                              │                      ▲
                              ▼                      │
                    ┌──────────────────┐             │
                    │    Temporal      │             │
                    │    Server        │             │
                    └──────────────────┘             │
                              │                      │
                              ▼                      │
                    ┌──────────────────┐             │
                    │  Temporal Worker │─────────────┘
                    │  (Agent Runs)    │
                    └──────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │   LLM Provider   │
                    └──────────────────┘
```

## Quick Start

### 1. API Server

```python
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from synapse import ThreadService, QuestionSchema
from synapse.streaming import BackgroundStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = FastAPI()

@app.post("/chat/stream")
async def stream_chat(message: str, thread_id: str = None):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})

    async def generate():
        async with ConnectionHandler(config) as conn:
            thread_service = ThreadService(conn)

            streaming_service = BackgroundStreamingService(
                thread_service=thread_service,
                config={
                    # Infrastructure
                    "redis_url": "redis://localhost:6379",
                    "temporal_host": "localhost:7233",
                    "temporal_namespace": "default",
                    "task_queue": "streaming-tasks",
                    "database_url": "postgresql+asyncpg://...",
                    
                    # API keys
                    "openai_api_key": "sk-...",
                    "anthropic_api_key": "sk-ant-...",
                    
                    # Optional: Vertex AI
                    "gcp_project_id": "my-project",
                    "cloud_ml_region": "us-east5",
                },
            )

            question = QuestionSchema(
                message=message,
                product="my-app",
                thread_id=thread_id,
                agent_type="super",  # Use orchestrator for background
            )

            async for event in streaming_service.stream_chat(
                question, {"user_id": "user-123"}
            ):
                yield event

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
```

### 2. Temporal Worker

Run this as a separate process:

```python
# worker.py
import asyncio
from temporalio.client import Client
from temporalio.worker import Worker
from synapse.streaming.temporal import (
    StreamingTaskWorkflow,
    run_streaming_task,
)

async def main():
    client = await Client.connect("localhost:7233")
    
    worker = Worker(
        client,
        task_queue="streaming-tasks",
        workflows=[StreamingTaskWorkflow],
        activities=[run_streaming_task],
    )
    
    print("Worker started on task queue: streaming-tasks")
    await worker.run()

if __name__ == "__main__":
    asyncio.run(main())
```

Run the worker:
```bash
python worker.py
```

## Configuration

```python
BackgroundStreamingService(
    thread_service=thread_service,
    config={
        # Required infrastructure
        "redis_url": "redis://localhost:6379",
        "temporal_host": "localhost:7233",
        "temporal_namespace": "default",
        "task_queue": "streaming-tasks",
        "database_url": "postgresql+asyncpg://...",
        
        # API keys
        "openai_api_key": "sk-...",
        "anthropic_api_key": "sk-ant-...",
        
        # Vertex AI (optional)
        "gcp_project_id": "my-project",
        "cloud_ml_region": "us-east5",
        
        # Timeouts
        "stream_timeout": 600,  # Max stream read time (seconds)
    },
)
```

## QuestionSchema Options

```python
QuestionSchema(
    message="Analyze this data",
    product="my-app",
    
    # Agent selection
    agent_type="super",                            # Orchestrator: super, unified_react
    agent_name="utility_agent",                    # Or specific agent
    
    # Model configuration
    model="gpt-4o",
    model_provider="openai",                       # openai, anthropic, anthropic-vertex
    
    # Direct LLM mode
    direct_llm=True,                               # Skip agent, call LLM directly
    
    # MCP tools
    mcp_configs={
        "zapier": {
            "transport": "streamable_http",
            "url": "https://mcp.zapier.com/api/v1/connect?token=..."
        }
    },
    
    # Thread management
    thread_id="uuid-string",
    parent_message_id="uuid-string",
    metadata={"key": "value"},
)
```

## Client Reconnection

A key benefit of background streaming is reconnection support. If a client disconnects, they can resume:

```python
@app.get("/chat/stream/{thread_id}")
async def resume_stream(thread_id: str):
    """Resume streaming for an active task on a thread."""
    async def generate():
        async with ConnectionHandler(config) as conn:
            thread_service = ThreadService(conn)
            streaming_service = BackgroundStreamingService(...)
            
            async for event in streaming_service.stream_chunks_for_thread(thread_id):
                yield event

    return StreamingResponse(generate(), media_type="text/event-stream")
```

## Stream Flow

1. **API receives request** - Creates thread/message in DB, starts Temporal workflow
2. **Workflow starts** - Temporal schedules the activity on a worker
3. **Worker executes agent** - Streams chunks to Redis via XADD
4. **API reads Redis** - Uses XREAD to get chunks and yield to client
5. **Completion** - Worker saves assistant message, sets status to COMPLETED

```
Client → API → Temporal → Worker → Redis ← API → Client
                            ↓
                          Database
```

## Redis Stream Format

Chunks are stored with key `stream:task:{task_id}`:

```
XADD stream:task:abc123 * chunk "x-token-...: {\"type\": \"streaming\", ...}"
```

Task status stored at `task_status:{task_id}`:
- `PENDING` - Task in progress
- `COMPLETED` - Task finished successfully
- `FAILED` - Task failed

## Scaling

### Horizontal Scaling

```
                    ┌─────────────┐
                    │   Worker 1  │
                    └─────────────┘
                           │
┌─────────────┐     ┌──────┴──────┐     ┌─────────────┐
│  API Pod 1  │────▶│   Temporal  │◀────│  Worker 2   │
│  API Pod 2  │────▶│   Server    │◀────│  Worker 3   │
│  API Pod 3  │────▶│             │◀────│  Worker 4   │
└─────────────┘     └─────────────┘     └─────────────┘
       │                                       │
       ▼                                       ▼
┌─────────────────────────────────────────────────────┐
│                    Redis Cluster                     │
└─────────────────────────────────────────────────────┘
```

### Worker Scaling

Add more workers to handle more concurrent tasks:

```bash
# Run multiple workers
python worker.py &
python worker.py &
python worker.py &
```

Temporal automatically distributes work across workers.

## Infrastructure Requirements

| Component | Purpose | Recommended |
|-----------|---------|-------------|
| Redis | Stream storage | Redis 6+ with Streams |
| Temporal | Workflow orchestration | Temporal Cloud or self-hosted |
| PostgreSQL | Thread/message storage | PostgreSQL 13+ |

## Advantages

- Horizontally scalable
- Reliable execution with Temporal
- Client reconnection support
- Long-running tasks don't block API
- Automatic retries on failure
- Task visibility and debugging via Temporal UI

## Limitations

- More infrastructure to manage
- Higher operational complexity
- Slightly higher latency (workflow overhead)
- Requires Temporal and Redis deployment
