# Synapse

A plug-and-play chat service library combining thread management with AI agent capabilities.

## Features

- **Plug-and-Play**: Pass your own PostgreSQL, Redis, and Temporal URLs
- **Thread Management**: Store and manage conversation threads with branching support
- **Message Threading**: Support for conversation trees with parent-child relationships
- **Agent Framework**: Abstract base classes for building AI-powered assistants
- **Streaming**: Real-time streaming with Temporal workflows and Redis Streams
- **Tool Registry**: Register and manage tools with response formatting
- **Async Database**: Full async support with SQLAlchemy and PostgreSQL

## Installation

```bash
pip install synapse
```

Or with Poetry:

```bash
poetry add synapse
```

For LangChain integration:

```bash
poetry add synapse --extras langchain
```

## Quick Start (Plug-and-Play)

The simplest way to use Synapse - pass your infrastructure URLs and go:

```python
from synapse import Synapse, QuestionSchema

# Pass your own URLs - fully configurable
async with Synapse({
    "database_url": "postgresql+asyncpg://user:pass@your-postgres:5432/db",
    "redis_url": "redis://your-redis:6379",
    "temporal_host": "your-temporal:7233",
    "temporal_namespace": "production",
    "temporal_task_queue": "my-streaming-tasks",
}) as synapse:
    
    question = QuestionSchema(
        message="Hello!",
        product="my-app",
        agent_type="conversational",
    )
    
    async for event in synapse.stream_chat(question, {"user_id": "123"}):
        print(event)
```

### Using Environment Variables

```python
from synapse import Synapse

# Reads from environment:
# DATABASE_URL, REDIS_URL, TEMPORAL_HOST, etc.
async with Synapse.from_env() as synapse:
    ...
```

### Using the Factory (More Control)

```python
from synapse import SynapseFactory

factory = SynapseFactory({
    "database_url": "postgresql+asyncpg://...",
    "redis_url": "redis://your-redis:6379",
    "temporal_host": "your-temporal:7233",
})

# Create individual components
async with factory.create_connection() as conn:
    thread_service = factory.create_thread_service(conn)
    redis = factory.create_redis_client()
    temporal = factory.create_temporal_client()
    
    await redis.connect()
    await temporal.connect()
    
    streaming = factory.create_streaming_service(
        thread_service, redis, temporal
    )
```

### Configuration Options

| Option | Environment Variable | Default |
|--------|---------------------|---------|
| `database_url` | `DATABASE_URL` | Required |
| `redis_url` | `REDIS_URL` | `redis://localhost:6379` |
| `temporal_host` | `TEMPORAL_HOST` | `localhost:7233` |
| `temporal_namespace` | `SYNAPSE_TEMPORAL_NAMESPACE` | `default` |
| `temporal_task_queue` | `SYNAPSE_TEMPORAL_TASK_QUEUE` | `streaming-tasks` |
| `stream_timeout` | `SYNAPSE_STREAM_TIMEOUT` | `300` |
| `stream_expiry` | `SYNAPSE_STREAM_EXPIRY` | `3600` |

## Manual Setup

### Thread Service

```python
from synapse import ThreadService, CreateThreadRequest, CreateMessageRequest
from synapse.core import SynapseConfig, ConnectionHandler

# Configure
config = SynapseConfig({
    "database_url": "postgresql://user:pass@localhost:5432/mydb"
})

# Create a thread
async with ConnectionHandler(config) as conn:
    service = ThreadService(conn)
    
    # Create thread
    thread = await service.create_thread(
        CreateThreadRequest(
            title="New Chat",
            product="my-app",
            user_id="user-123"
        )
    )
    
    # Add message
    message = await service.create_thread_message(
        CreateMessageRequest(
            role="user",
            content="Hello!",
            product="my-app",
            thread_uuid=thread.id
        ),
        user_id="user-123"
    )
    
    # Get conversation
    messages = await service.get_thread_messages(thread.id)
```

### Custom Agent

```python
from synapse import BaseAgent
from synapse.tools import tool, register_tool

# Define a tool
@tool(name="greet", description="Greet a user")
async def greet_tool(name: str) -> str:
    return f"Hello, {name}!"

# Create agent
class MyAgent(BaseAgent):
    name = "my_agent"
    description = "A friendly assistant"
    
    async def list_tools(self):
        return [greet_tool]
    
    async def create_agent(self):
        # Setup with LangChain/LangGraph
        from langgraph.prebuilt import create_react_agent
        
        self.agent = create_react_agent(
            model=self.model,
            tools=await self.list_tools(),
        )
        return self

# Use agent
agent = MyAgent(config={"model_name": "gpt-4"})
async for response in agent.run({"messages": [{"role": "user", "content": "Hi!"}]}):
    print(response)
```

### Tool Registry

```python
from synapse.tools import register_tool, get_tool, ToolRegistry

# Register with decorator
@register_tool(
    name="search",
    description="Search for information",
    response_format={
        "message": {"action": "Searching"},
        "name": "search",
        "type": "toolStart",
        "detail": {"query": "$query", "content": "$content"}
    }
)
async def search_tool(query: str) -> str:
    return f"Results for: {query}"

# Or register directly
registry = ToolRegistry()
registry.register(
    search_tool,
    name="search",
    response_format={...}
)
```

### Streaming Service

```python
from synapse import (
    StreamingService, QuestionSchema,
    RedisClient, TemporalClient, ThreadService
)
from synapse.core import SynapseConfig, ConnectionHandler

# Initialize clients
config = SynapseConfig({"database_url": "postgresql://..."})
redis = RedisClient("redis://localhost:6379")
temporal = TemporalClient("localhost:7233")

await redis.connect()
await temporal.connect()

async with ConnectionHandler(config) as conn:
    thread_service = ThreadService(conn)
    
    streaming = StreamingService(
        thread_service=thread_service,
        redis_client=redis,
        temporal_client=temporal,
    )
    
    question = QuestionSchema(
        message="Hello!",
        product="my-app",
        agent_type="conversational",
    )
    
    async for event in streaming.stream_chat(question, {"user_id": "123"}):
        # Each event is SSE formatted
        print(event)
```

### Running Streaming Worker

```python
from synapse import create_streaming_worker, RedisClient
from synapse.streaming import TemporalClient
from temporalio.client import Client

# Connect to Temporal and Redis
temporal_client = await Client.connect("localhost:7233")
redis_client = RedisClient("redis://localhost:6379")
await redis_client.connect()

# Create and run worker
worker = await create_streaming_worker(
    client=temporal_client,
    task_queue="streaming-tasks",
    agent_registry={"conversational": MyAgent},
    redis_client=redis_client,
)
await worker.run()
```

## Architecture

```
synapse/
├── core/           # Configuration, logging, database
├── chat/           # Thread and message management
├── agents/         # Agent framework
├── tools/          # Tool registration
├── streaming/      # Streaming with Temporal and Redis
│   └── temporal/   # Workflow, activities, worker
└── utils/          # SQLAlchemy utilities
```

## Database Migrations

Synapse uses Alembic for database migrations.

```bash
# Set database URL
export DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/synapse"

# Run all migrations
alembic upgrade head

# Or use the helper script
./scripts/migrate.sh upgrade

# Create new migration after model changes
./scripts/migrate.sh revision "Add new field to Thread"

# Check current version
./scripts/migrate.sh current

# Rollback one migration
./scripts/migrate.sh downgrade
```

## Database Models

### Thread
- `id`: UUID primary key
- `title`: Thread title
- `user_id`: Owner user ID
- `org_id`: Organization ID
- `product`: Product identifier
- `meta`: JSON metadata
- `agent_type`: analytics or conversational

### ThreadMessage
- `id`: UUID primary key
- `thread_uuid`: Parent thread ID
- `parent_message_id`: For branching conversations
- `content`: JSONB message content
- `role`: user, assistant, system, or tool

## License

MIT License
