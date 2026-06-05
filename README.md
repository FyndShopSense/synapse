# Synapse

A plug-and-play AI chat service library with thread management, multi-provider LLM support, and streaming capabilities.

**Framework Agnostic** - Works with FastAPI, Flask, Django, Starlette, or any Python async framework.

## Features

- **Framework Agnostic** - No web framework dependencies, use with any Python app
- **Multiple Streaming Modes** - Direct (in-process) or Background (Temporal + Redis)
- **Multi-Provider LLM Support** - OpenAI, Anthropic, Anthropic Vertex AI
- **MCP Integration** - Connect external tools via Model Context Protocol
- **Thread Management** - Conversation history with branching support
- **Agent Framework** - Build custom AI agents with tool support
- **Async by Default** - Full async support with SQLAlchemy and PostgreSQL

## Installation

Install directly from GitHub (not yet published on PyPI):

```bash
# Using pip with SSH
pip install git+ssh://git@github.com/FyndShopSense/synapse.git

# Using pip with HTTPS
pip install git+https://github.com/FyndShopSense/synapse.git

# Specific branch or tag
pip install git+ssh://git@github.com/FyndShopSense/synapse.git@main
pip install git+ssh://git@github.com/FyndShopSense/synapse.git@v0.1.0
```

Or with Poetry:
```bash
# Using SSH
poetry add git+ssh://git@github.com/FyndShopSense/synapse.git

# Using HTTPS
poetry add git+https://github.com/FyndShopSense/synapse.git
```

Or add to `requirements.txt`:
```
synapse @ git+ssh://git@github.com/FyndShopSense/synapse.git
```

Or add to `pyproject.toml`:
```toml
[tool.poetry.dependencies]
synapse = { git = "ssh://git@github.com/FyndShopSense/synapse.git", branch = "main" }
```

## Choose Your Streaming Approach

| Approach | Use Case | Infrastructure |
|----------|----------|----------------|
| [Direct Streaming](docs/DIRECT_STREAMING.md) | Development, simple deployments | Database only |
| [Background Streaming](docs/BACKGROUND_STREAMING.md) | Production, scalable | Database + Redis + Temporal |

## Quick Start

### Direct Streaming (Simplest)

```python
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = FastAPI()

@app.post("/chat/stream")
async def stream_chat(message: str):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://user:pass@localhost/db"})

    async def generate():
        async with ConnectionHandler(config) as conn:
            service = DirectStreamingService(
                thread_service=ThreadService(conn),
                agent_config={
                    "model_name": "gpt-4o",
                    "openai_api_key": "sk-...",
                },
            )

            question = QuestionSchema(
                message=message,
                product="my-app",
                agent_type="conversational",
            )

            async for event in service.stream_chat(question, {"user_id": "user-123"}):
                yield event

    return StreamingResponse(generate(), media_type="text/event-stream")
```

### Background Streaming (Production)

```python
from synapse.streaming import BackgroundStreamingService

service = BackgroundStreamingService(
    thread_service=thread_service,
    config={
        "redis_url": "redis://localhost:6379",
        "temporal_host": "localhost:7233",
        "task_queue": "streaming-tasks",
        "database_url": "postgresql+asyncpg://...",
        "openai_api_key": "sk-...",
    },
)

async for event in service.stream_chat(question, user_data):
    yield event
```

See [Background Streaming Guide](docs/BACKGROUND_STREAMING.md) for worker setup.

## API Reference

### QuestionSchema

```python
QuestionSchema(
    # Required
    message="Your question here",
    product="my-app",
    
    # Agent selection (pick one)
    agent_type="conversational",       # conversational, analytics, super, unified_react
    agent_name="utility_agent",        # Or specific agent name
    
    # Thread management
    thread_id="uuid-string",           # Continue existing thread
    parent_message_id="uuid-string",   # For branching conversations
    
    # Model configuration
    model="gpt-4o",                    # Model name
    model_provider="openai",           # openai, anthropic, anthropic-vertex
    
    # Direct LLM (no agent)
    direct_llm=True,                   # Bypass agent, call LLM directly
    
    # MCP tools
    mcp_configs={
        "zapier": {
            "transport": "streamable_http",
            "url": "https://mcp.zapier.com/api/v1/connect?token=..."
        }
    },
    
    # Metadata
    metadata={"key": "value"},
)
```

### Stream Event Format

Events are prefixed with a token for parsing:

```
x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3: {"type": "streaming", "content": "Hello"}
```

| Event Type | Description |
|------------|-------------|
| `thread_created` | New thread ID |
| `user_message_created` | User message ID |
| `streaming` | Text chunk from agent |
| `supervisor_streaming` | Text chunk (direct_llm mode) |
| `toolStart` | Tool execution started |
| `toolUsed` | Tool execution completed |
| `consolidated_data` | Files, links, charts from tools |
| `ai_message_created` | Assistant message ID |
| `stream_end` | Stream completed |
| `error` | Error occurred |

### Client-Side Parsing

```javascript
const STREAM_TOKEN = "x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3";

const response = await fetch("/chat/stream", { method: "POST", body: JSON.stringify({ message }) });
const reader = response.body.getReader();

while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    
    const text = new TextDecoder().decode(value);
    for (const line of text.split("\n")) {
        if (line.startsWith(STREAM_TOKEN + ": ")) {
            const event = JSON.parse(line.slice(STREAM_TOKEN.length + 2));
            if (event.type === "streaming") {
                appendToChat(event.content);
            }
        }
    }
}
```

## Documentation

| Guide | Description |
|-------|-------------|
| [Direct Streaming](docs/DIRECT_STREAMING.md) | In-process streaming setup |
| [Background Streaming](docs/BACKGROUND_STREAMING.md) | Temporal + Redis setup |
| [Stream Events](docs/STREAM_EVENTS.md) | Event types and client parsing |
| [Model Providers](docs/MODEL_PROVIDERS.md) | OpenAI, Anthropic, Vertex AI |
| [MCP Integration](docs/MCP_INTEGRATION.md) | External tools (Zapier, etc.) |
| [Framework Examples](docs/FRAMEWORK_EXAMPLES.md) | FastAPI, Flask, Django, Starlette, aiohttp |
| [Error Handling](docs/ERROR_HANDLING.md) | Exception hierarchy and custom handlers |

## Model Providers

```python
# OpenAI (auto-detected)
QuestionSchema(model="gpt-4o", ...)

# Anthropic (auto-detected)
QuestionSchema(model="claude-3-5-sonnet-20240620", ...)

# Anthropic via Vertex AI
QuestionSchema(model="claude-opus-4-8", model_provider="anthropic-vertex", ...)

# New/unknown models - specify provider
QuestionSchema(model="gpt-5-preview", model_provider="openai", ...)
```

See [Model Providers Guide](docs/MODEL_PROVIDERS.md) for configuration details.

## MCP Integration

Connect external tools via Model Context Protocol:

```python
QuestionSchema(
    message="Send a Slack message to #general",
    agent_type="unified_react",
    mcp_configs={
        "zapier": {
            "transport": "streamable_http",
            "url": "https://mcp.zapier.com/api/v1/connect?token=YOUR_TOKEN"
        }
    }
)
```

See [MCP Integration Guide](docs/MCP_INTEGRATION.md) for more examples.

## Thread Management

```python
from synapse import ThreadService, CreateThreadRequest, CreateMessageRequest
from synapse.core import SynapseConfig, ConnectionHandler

config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})

async with ConnectionHandler(config) as conn:
    service = ThreadService(conn)
    
    # Create thread
    thread = await service.create_thread(
        CreateThreadRequest(title="Chat", product="my-app", user_id="user-123")
    )
    
    # Add message
    message = await service.create_thread_message(
        CreateMessageRequest(
            role="user",
            content="Hello!",
            product="my-app",
            thread_uuid=thread.id,
        ),
        user_id="user-123"
    )
    
    # Get conversation history
    messages = await service.get_thread_messages(thread.id)
```

## Custom Agents

```python
from synapse.ai_genetic.core.base_agent import BaseAgent
from langchain_core.tools import tool
from langgraph.prebuilt import create_react_agent

@tool
def my_tool(query: str) -> str:
    """Search for information."""
    return f"Results for: {query}"

class MyAgent(BaseAgent):
    name = "my_agent"
    description = "Custom agent"
    
    async def list_tools(self):
        tools = [my_tool]
        # Add MCP tools if configured
        tools.extend(await self.get_mcp_tools())
        return tools
    
    async def create_agent(self):
        self.agent = create_react_agent(
            model=self.model,
            tools=await self.list_tools(),
        )
        return self
```

## Configuration

| Option | Environment Variable | Default |
|--------|---------------------|---------|
| `database_url` | `DATABASE_URL` | Required |
| `redis_url` | `REDIS_URL` | `redis://localhost:6379` |
| `temporal_host` | `TEMPORAL_HOST` | `localhost:7233` |
| `openai_api_key` | `OPENAI_API_KEY` | - |
| `anthropic_api_key` | `ANTHROPIC_API_KEY` | - |
| `gcp_project_id` | `GCP_PROJECT_ID` | - |
| `cloud_ml_region` | `CLOUD_ML_REGION` | - |

## Database Setup

```bash
# Set database URL
export DATABASE_URL="postgresql+asyncpg://user:pass@localhost:5432/synapse"

# Run migrations
alembic upgrade head
```

## Architecture

```
synapse/
├── core/              # Configuration, database, logging
├── chat/              # Thread and message management
├── ai_genetic/        # Agent framework
│   ├── agents/        # Built-in agents
│   ├── orchestrators/ # SuperAgent, UnifiedReactAgent
│   ├── services/      # ModelManager, MCPService
│   └── tools/         # Tool utilities
└── streaming/         # Streaming services
    ├── direct_streaming.py      # In-process streaming
    ├── background_streaming.py  # Temporal + Redis
    └── temporal/                # Workflow, activities
```

## License

MIT License
