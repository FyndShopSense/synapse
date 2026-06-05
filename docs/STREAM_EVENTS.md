# Stream Event Reference

Complete reference for all streaming event types and their formats.

## Event Format

All events are prefixed with a stream token:

```
x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3: {"type": "...", ...}
```

The token is constant: `x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3`

## Event Types

### thread_created

Emitted when a new thread is created.

```json
{
  "type": "thread_created",
  "content": "019e92a2-dd76-756d-b1a2-e8e2248d9d03"
}
```

### user_message_created

Emitted when the user message is saved to the database.

```json
{
  "type": "user_message_created",
  "content": "019e92a2-df0b-7abf-9db7-4db5df0748e4"
}
```

### streaming

Text content chunks from an agent (with agent tag).

```json
{
  "message": {},
  "name": "utility_agent",
  "type": "streaming",
  "content": "Hello! How can I help you today?",
  "detail": {}
}
```

### supervisor_streaming

Text content chunks from supervisor or direct LLM mode.

```json
{
  "message": {},
  "name": "supervisor_agent",
  "type": "supervisor_streaming",
  "content": "Let me help you with that.",
  "detail": {}
}
```

Use `supervisor_streaming` when:
- `direct_llm=True` (no agent involved)
- Response from the supervisor in orchestrator mode

### toolStart

Emitted when a tool starts executing.

```json
{
  "type": "toolStart",
  "name": "calculate",
  "message": {
    "text": "Calculating..."
  },
  "detail": {
    "operation": "add",
    "a": 5,
    "b": 3
  },
  "run_id": "abc123"
}
```

### toolUsed

Emitted when a tool completes execution.

```json
{
  "type": "toolUsed",
  "name": "calculate",
  "message": {
    "text": "Calculation complete"
  },
  "detail": {
    "result": "8"
  },
  "call_id": "call_xyz",
  "run_id": "abc123"
}
```

### agentUsed

Emitted when a sub-agent is invoked (orchestrator mode).

```json
{
  "type": "agentUsed",
  "name": "moodboard_agent",
  "message": {
    "text": "Delegating to moodboard agent"
  },
  "detail": {},
  "run_id": "abc123"
}
```

### consolidated_data

Emitted after all tool calls complete. Contains extracted links, files, and charts.

```json
{
  "type": "consolidated_data",
  "content": [
    {
      "type": "link",
      "filename": "report.pdf",
      "extension": ".pdf",
      "filetype": "pdf",
      "link": "https://storage.example.com/report.pdf"
    },
    {
      "type": "chart",
      "data": {
        "type": "bar",
        "title": "Sales by Region",
        "elements": [...]
      }
    }
  ]
}
```

### ai_message_created

Emitted when the assistant message is saved to the database.

```json
{
  "type": "ai_message_created",
  "content": "019e92a2-e123-7abf-9db7-4db5df0748e5"
}
```

### stream_end

Emitted when streaming is complete.

```json
{
  "type": "stream_end",
  "content": ""
}
```

### error

Emitted when an error occurs.

```json
{
  "type": "error",
  "content": "Failed to connect to OpenAI API"
}
```

## Event Order

Typical event sequence for a successful request:

```
1. thread_created (if new thread)
2. user_message_created
3. toolStart (0 or more)
4. streaming / supervisor_streaming (multiple chunks)
5. toolUsed (0 or more)
6. consolidated_data (if tools produced files/links)
7. ai_message_created
8. stream_end
```

## Client Implementation

### JavaScript/TypeScript

```typescript
const STREAM_TOKEN = "x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3";

interface StreamEvent {
  type: string;
  content?: string;
  name?: string;
  message?: { text: string };
  detail?: Record<string, any>;
}

async function* parseStream(response: Response): AsyncGenerator<StreamEvent> {
  const reader = response.body!.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith(STREAM_TOKEN + ": ")) {
        const json = line.slice(STREAM_TOKEN.length + 2);
        yield JSON.parse(json);
      }
    }
  }
}

// Usage
const response = await fetch("/chat/stream", { method: "POST", body: ... });
for await (const event of parseStream(response)) {
  switch (event.type) {
    case "streaming":
    case "supervisor_streaming":
      appendText(event.content);
      break;
    case "toolStart":
      showToolIndicator(event.name);
      break;
    case "toolUsed":
      hideToolIndicator();
      break;
    case "consolidated_data":
      renderFiles(event.content);
      break;
    case "error":
      showError(event.content);
      break;
    case "stream_end":
      finishStream();
      break;
  }
}
```

### Python Client

```python
import httpx

STREAM_TOKEN = "x-token-9f8a7c2bfa4e49bd83c6aef78b29c1d3"

async def stream_chat(message: str):
    async with httpx.AsyncClient() as client:
        async with client.stream(
            "POST",
            "http://localhost:8000/chat/stream",
            json={"message": message},
        ) as response:
            async for line in response.aiter_lines():
                if line.startswith(f"{STREAM_TOKEN}: "):
                    event = json.loads(line[len(STREAM_TOKEN) + 2:])
                    yield event
```

### React Hook

```typescript
import { useState, useCallback } from 'react';

interface Message {
  role: 'user' | 'assistant';
  content: string;
}

export function useChat() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [isLoading, setIsLoading] = useState(false);

  const sendMessage = useCallback(async (message: string) => {
    setMessages(prev => [...prev, { role: 'user', content: message }]);
    setIsLoading(true);
    
    let assistantContent = '';
    setMessages(prev => [...prev, { role: 'assistant', content: '' }]);

    const response = await fetch('/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message }),
    });

    for await (const event of parseStream(response)) {
      if (event.type === 'streaming' || event.type === 'supervisor_streaming') {
        assistantContent += event.content;
        setMessages(prev => [
          ...prev.slice(0, -1),
          { role: 'assistant', content: assistantContent },
        ]);
      }
    }

    setIsLoading(false);
  }, []);

  return { messages, sendMessage, isLoading };
}
```

## Stored Message Format

The assistant message stored in the database contains all events as structured blocks:

```json
[
  {"type": "toolStart", "name": "search", ...},
  {"type": "toolUsed", "name": "search", ...},
  {"type": "streaming", "content": "Based on the search results..."},
  {"type": "consolidated_data", "content": [...]}
]
```

This allows replaying the full interaction when loading thread history.
