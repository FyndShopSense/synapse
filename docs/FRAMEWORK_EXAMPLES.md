# Framework Integration Examples

Synapse is framework agnostic - it has no web framework dependencies. Here are examples for popular Python frameworks.

## Core Usage (No Framework)

```python
import asyncio
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

async def chat(message: str):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async with ConnectionHandler(config) as conn:
        service = DirectStreamingService(
            thread_service=ThreadService(conn),
            agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
        )
        
        question = QuestionSchema(message=message, product="my-app")
        
        async for event in service.stream_chat(question, {"user_id": "123"}):
            print(event)

# Run
asyncio.run(chat("Hello!"))
```

## FastAPI

```python
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = FastAPI()

@app.post("/chat/stream")
async def stream_chat(message: str):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async def generate():
        async with ConnectionHandler(config) as conn:
            service = DirectStreamingService(
                thread_service=ThreadService(conn),
                agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
            )
            question = QuestionSchema(message=message, product="my-app")
            async for event in service.stream_chat(question, {"user_id": "123"}):
                yield event
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
```

## Flask (with async support)

```python
from flask import Flask, Response, request
import asyncio
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = Flask(__name__)

async def generate_stream(message: str):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async with ConnectionHandler(config) as conn:
        service = DirectStreamingService(
            thread_service=ThreadService(conn),
            agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
        )
        question = QuestionSchema(message=message, product="my-app")
        async for event in service.stream_chat(question, {"user_id": "123"}):
            yield event

def sync_generator(message: str):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        async_gen = generate_stream(message)
        while True:
            try:
                yield loop.run_until_complete(async_gen.__anext__())
            except StopAsyncIteration:
                break
    finally:
        loop.close()

@app.route("/chat/stream", methods=["POST"])
def stream_chat():
    message = request.json.get("message")
    return Response(
        sync_generator(message),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )
```

## Flask with Quart (Native Async)

```python
from quart import Quart, Response, request
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = Quart(__name__)

@app.route("/chat/stream", methods=["POST"])
async def stream_chat():
    data = await request.get_json()
    message = data.get("message")
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async def generate():
        async with ConnectionHandler(config) as conn:
            service = DirectStreamingService(
                thread_service=ThreadService(conn),
                agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
            )
            question = QuestionSchema(message=message, product="my-app")
            async for event in service.stream_chat(question, {"user_id": "123"}):
                yield event
    
    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )
```

## Django (with async views)

```python
# views.py
from django.http import StreamingHttpResponse
from asgiref.sync import sync_to_async
import asyncio
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

async def generate_stream(message: str):
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async with ConnectionHandler(config) as conn:
        service = DirectStreamingService(
            thread_service=ThreadService(conn),
            agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
        )
        question = QuestionSchema(message=message, product="my-app")
        async for event in service.stream_chat(question, {"user_id": "123"}):
            yield event

# Django 4.1+ async view
async def stream_chat(request):
    import json
    body = json.loads(request.body)
    message = body.get("message")
    
    async def event_stream():
        async for event in generate_stream(message):
            yield event
    
    response = StreamingHttpResponse(
        event_stream(),
        content_type="text/event-stream",
    )
    response["Cache-Control"] = "no-cache"
    return response

# urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("chat/stream", views.stream_chat),
]
```

## Starlette

```python
from starlette.applications import Starlette
from starlette.responses import StreamingResponse
from starlette.routing import Route
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

async def stream_chat(request):
    body = await request.json()
    message = body.get("message")
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async def generate():
        async with ConnectionHandler(config) as conn:
            service = DirectStreamingService(
                thread_service=ThreadService(conn),
                agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
            )
            question = QuestionSchema(message=message, product="my-app")
            async for event in service.stream_chat(question, {"user_id": "123"}):
                yield event
    
    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )

app = Starlette(routes=[
    Route("/chat/stream", stream_chat, methods=["POST"]),
])
```

## aiohttp

```python
from aiohttp import web
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

async def stream_chat(request):
    body = await request.json()
    message = body.get("message")
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    response = web.StreamResponse(
        status=200,
        headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
        },
    )
    await response.prepare(request)
    
    async with ConnectionHandler(config) as conn:
        service = DirectStreamingService(
            thread_service=ThreadService(conn),
            agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
        )
        question = QuestionSchema(message=message, product="my-app")
        async for event in service.stream_chat(question, {"user_id": "123"}):
            await response.write(event.encode())
    
    return response

app = web.Application()
app.router.add_post("/chat/stream", stream_chat)
```

## Sanic

```python
from sanic import Sanic
from sanic.response import stream
from synapse import ThreadService, QuestionSchema
from synapse.streaming import DirectStreamingService
from synapse.core import SynapseConfig, ConnectionHandler

app = Sanic("ChatApp")

@app.post("/chat/stream")
async def stream_chat(request):
    message = request.json.get("message")
    config = SynapseConfig({"database_url": "postgresql+asyncpg://..."})
    
    async def generate(response):
        async with ConnectionHandler(config) as conn:
            service = DirectStreamingService(
                thread_service=ThreadService(conn),
                agent_config={"model_name": "gpt-4o", "openai_api_key": "sk-..."},
            )
            question = QuestionSchema(message=message, product="my-app")
            async for event in service.stream_chat(question, {"user_id": "123"}):
                await response.write(event)
    
    return stream(
        generate,
        content_type="text/event-stream",
        headers={"Cache-Control": "no-cache"},
    )
```

## Non-Streaming Usage

All frameworks can use the non-streaming `invoke_chat` method:

```python
result = await service.invoke_chat(question, {"user_id": "123"})
# Returns: {"thread_id": "...", "message_id": "...", "content": "..."}
```

## Key Points

1. **Synapse is async-first** - All methods are async, use `await`
2. **No framework lock-in** - Just async generators and functions
3. **Streaming returns strings** - Each `yield` is an SSE-formatted string
4. **Connection management** - Use `ConnectionHandler` context manager
5. **Thread-safe** - Each request gets its own connection
