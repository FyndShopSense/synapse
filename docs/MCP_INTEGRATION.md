# MCP Integration (Model Context Protocol)

MCP allows you to connect external tools and services to your AI agents. Synapse supports MCP via the `langchain_mcp_adapters` library.

## What is MCP?

Model Context Protocol (MCP) is a standard for connecting AI models to external tools and data sources. Examples include:

- **Zapier MCP** - Connect to 6000+ apps (Gmail, Slack, Sheets, etc.)
- **Filesystem MCP** - Read/write local files
- **Database MCP** - Query databases
- **Custom MCP servers** - Build your own

## Quick Start

Pass MCP configs in your request:

```python
question = QuestionSchema(
    message="Send an email to john@example.com saying hello",
    product="my-app",
    agent_type="unified_react",
    mcp_configs={
        "zapier": {
            "transport": "streamable_http",
            "url": "https://mcp.zapier.com/api/v1/connect?token=YOUR_TOKEN"
        }
    }
)
```

## Supported Transports

| Transport | Use Case | Example |
|-----------|----------|---------|
| `streamable_http` | HTTP-based MCP servers | Zapier, remote APIs |
| `stdio` | Local process-based servers | Local tools |
| `sse` | Server-Sent Events | Real-time servers |
| `websocket` | WebSocket connections | Bidirectional comms |

## Configuration Format

```python
mcp_configs = {
    "server_name": {
        "transport": "streamable_http",  # or stdio, sse, websocket
        "url": "https://...",            # For HTTP/SSE/WebSocket
        # OR for stdio:
        "command": "python",
        "args": ["/path/to/server.py"],
    }
}
```

## Examples

### Zapier MCP

Connect to Zapier to access Gmail, Slack, Google Sheets, and 6000+ other apps:

```python
QuestionSchema(
    message="Send a Slack message to #general saying 'Hello team!'",
    product="my-app",
    agent_type="unified_react",
    mcp_configs={
        "zapier": {
            "transport": "streamable_http",
            "url": "https://mcp.zapier.com/api/v1/connect?token=YOUR_ZAPIER_TOKEN"
        }
    }
)
```

Get your Zapier MCP token at: https://actions.zapier.com/mcp

### Multiple MCP Servers

```python
mcp_configs = {
    "zapier": {
        "transport": "streamable_http",
        "url": "https://mcp.zapier.com/api/v1/connect?token=..."
    },
    "filesystem": {
        "transport": "stdio",
        "command": "npx",
        "args": ["-y", "@anthropic/mcp-server-filesystem", "/path/to/allowed/dir"]
    },
    "custom_api": {
        "transport": "streamable_http",
        "url": "https://your-api.com/mcp"
    }
}
```

### Local MCP Server (stdio)

```python
mcp_configs = {
    "my_local_tools": {
        "transport": "stdio",
        "command": "python",
        "args": ["/path/to/my_mcp_server.py"]
    }
}
```

## Agent Support

MCP tools are automatically loaded for these agents:

| Agent | MCP Support |
|-------|-------------|
| `UnifiedReactAgent` (unified_react) | Full support |
| `SuperAgent` (super) | Via sub-agents |
| `UtilityAgent` | Full support |
| `MoodboardAgent` | Full support |
| Custom agents extending `BaseAgent` | Via `get_mcp_tools()` |

## Using in Custom Agents

If you create a custom agent, add MCP support:

```python
from synapse.ai_genetic.core.base_agent import BaseAgent

class MyCustomAgent(BaseAgent):
    async def list_tools(self):
        tools = []
        
        # Your custom tools
        tools.append(my_custom_tool)
        
        # Add MCP tools (inherited from BaseAgent)
        mcp_tools = await self.get_mcp_tools()
        tools.extend(mcp_tools)
        
        return tools
```

## API Request Examples

### Direct Streaming

```bash
curl -X POST http://localhost:8000/chat/stream \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Send an email via Zapier",
    "product": "my-app",
    "agent_type": "unified_react",
    "mcp_configs": {
      "zapier": {
        "transport": "streamable_http",
        "url": "https://mcp.zapier.com/api/v1/connect?token=YOUR_TOKEN"
      }
    }
  }'
```

### Background Streaming

```bash
curl -X POST http://localhost:8000/chat/stream-background \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Search Google Sheets for sales data",
    "product": "my-app",
    "agent_type": "super",
    "mcp_configs": {
      "zapier": {
        "transport": "streamable_http",
        "url": "https://mcp.zapier.com/api/v1/connect?token=YOUR_TOKEN"
      }
    }
  }'
```

## Stream Events for MCP Tools

MCP tools emit the same events as regular tools:

```json
// Tool starting
{"type": "toolStart", "name": "zapier_send_email", "message": {"text": "Using zapier_send_email"}, "detail": {...}}

// Tool completed
{"type": "toolUsed", "name": "zapier_send_email", "message": {"text": "Completed zapier_send_email"}, "detail": {"result": "..."}}
```

## Debugging

Enable logging to see MCP tool loading:

```python
import logging
logging.getLogger("synapse.ai_genetic.services.mcp_service").setLevel(logging.DEBUG)
```

You'll see:
```
Successfully loaded 15 tools from MCP server: zapier
```

## Best Practices

1. **Token Security** - Store MCP tokens in environment variables, not in code
2. **Error Handling** - MCP servers may be unavailable; handle gracefully
3. **Rate Limits** - External services have rate limits; implement backoff
4. **Testing** - Test MCP integrations in development before production

## Building Custom MCP Servers

See the MCP specification: https://spec.modelcontextprotocol.io/

Example Python MCP server:

```python
from mcp import Server, Tool

server = Server()

@server.tool("my_tool")
async def my_tool(param: str) -> str:
    return f"Result for {param}"

if __name__ == "__main__":
    server.run()
```
