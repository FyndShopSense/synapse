# Direct Streaming

Direct streaming runs the AI agent in-process with your application. This is the simplest approach - no external infrastructure required beyond the database.

## When to Use

- Development and testing
- Simple deployments
- Low to medium traffic
- When you want minimal infrastructure

## Architecture

```
┌─────────────┐     ┌──────────────────────┐     ┌────────────┐
│   Client    │────▶│  Your Application    │────▶│  Database  │
│  (Browser)  │◀────│  (DirectStreaming)   │◀────│ (Postgres) │
└─────────────┘     └──────────────────────┘     └────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │   LLM Provider   │
                    │ (OpenAI/Anthropic)│
                    └──────────────────┘
```

## Quick Start

```python
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = FastAPI()

@app.post("/chat/stream")
async def stream_chat(message: str, thread_id: str = None):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})

    async def generate():
        async with ConnectionHandler(config) as conn:
            thread_service = ThreadService(conn)

            streaming_service = DirectStreamingService(
                thread_service=thread_service,
                agent_config={
                    "model_name": "gpt-4o",
                    "openai_api_key": "sk-...",
                },
            )

            question = QuestionSchema(
                message=message,
                product="my-app",
                thread_id=thread_id,
                agent_type="conversational",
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
        },
    )
```

## Configuration Options

```python
DirectStreamingService(
    thread_service=thread_service,
    agent_config={
        # Model configuration
        "model_name": "gpt-4o",                    # Model to use
        "model_provider": "openai",                # Optional: openai, anthropic, anthropic-vertex
        
        # API keys
        "openai_api_key": "sk-...",
        "anthropic_api_key": "sk-ant-...",
        
        # For Anthropic Vertex AI
        "gcp_project_id": "my-project",
        "cloud_ml_region": "us-east5",
        
        # MCP (Model Context Protocol) servers
        "mcp_configs": {
            "zapier": {
                "transport": "streamable_http",
                "url": "https://mcp.zapier.com/api/v1/connect?token=..."
            }
        },
    },
)
```

## QuestionSchema Options

```python
QuestionSchema(
    message="Hello!",                              # Required: User message
    product="my-app",                              # Required: Product identifier
    
    # Thread management
    thread_id="uuid-string",                       # Continue existing thread
    parent_message_id="uuid-string",               # For branching conversations
    
    # Agent selection (choose one)
    agent_type="conversational",                   # Use agent type: conversational, analytics, super
    agent_name="utility_agent",                    # Or specify exact agent name
    
    # Model override
    model="gpt-4o",                                # Override default model
    model_provider="openai",                       # Required for unknown models
    
    # Direct LLM mode (no agent)
    direct_llm=True,                               # Bypass agent, call LLM directly
    
    # MCP tools
    mcp_configs={...},                             # External tool servers
    
    # Additional data
    metadata={"key": "value"},                     # Custom metadata
)
```

## Stream Event Format

All events are prefixed with a stream token for parsing:

```
x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3: {"type": "...", "content": "..."}
```

### Event Types

| Type | Description |
|------|-------------|
| `thread_created` | New thread created, content is thread_id |
| `user_message_created` | User message saved, content is message_id |
| `streaming` | Text chunk from agent |
| `supervisor_streaming` | Text chunk from supervisor/direct_llm |
| `toolStart` | Tool execution started |
| `toolUsed` | Tool execution completed |
| `agentUsed` | Sub-agent was invoked |
| `consolidated_data` | Links, charts, files from tools |
| `ai_message_created` | Assistant message saved |
| `stream_end` | Stream completed |
| `error` | Error occurred |

## Client-Side Parsing (JavaScript)

```javascript
const STREAM_TOKEN = "x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3";

async function streamChat(message) {
    const response = await fetch("/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message }),
    });

    const reader = response.body.getReader();
    const decoder = new TextDecoder();

    while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        const text = decoder.decode(value);
        const lines = text.split("\n").filter(line => line.trim());

        for (const line of lines) {
            if (line.startsWith(STREAM_TOKEN + ": ")) {
                const json = line.slice(STREAM_TOKEN.length + 2);
                const event = JSON.parse(json);
                
                switch (event.type) {
                    case "streaming":
                    case "supervisor_streaming":
                        // Append to chat UI
                        appendText(event.content);
                        break;
                    case "toolStart":
                        showToolIndicator(event.name);
                        break;
                    case "toolUsed":
                        hideToolIndicator();
                        break;
                    case "error":
                        showError(event.content);
                        break;
                }
            }
        }
    }
}
```

## Non-Streaming (Invoke)

For cases where you don't need streaming:

```python
result = await streaming_service.invoke_chat(question, user_data)
# Returns: {"thread_id": "...", "message_id": "...", "content": "..."}
```

## Advantages

- Simple setup - just database required
- No additional infrastructure (Redis, Temporal)
- Lower latency for simple use cases
- Easy debugging - everything runs in-process

## Limitations

- Not horizontally scalable
- Long-running tasks block the request
- No reconnection support
- Process crash loses in-flight requests
