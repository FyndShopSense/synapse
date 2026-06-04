#!/usr/bin/env python3
"""
Quick validation script for Synapse streaming module.

This script tests the streaming module components without requiring
external infrastructure (PostgreSQL, Redis, Temporal).

Run with:
    python tests/integration/test_quick_validation.py
"""

import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))


async def test_schemas():
    """Test schema creation and serialization."""
    print("Testing schemas...")

    from synapse.streaming.schemas import (
        QuestionSchema,
        StreamEvent,
        StreamEventType,
        StreamingTaskInput,
        StreamingTaskResult,
        StreamChunk,
    )

    # Test QuestionSchema
    question = QuestionSchema(
        message="Hello, world!",
        product="test-product",
        agent_type="conversational",
        thread_id="thread-123",
        metadata={"key": "value"},
    )
    assert question.message == "Hello, world!"
    assert question.product == "test-product"
    print("  ✓ QuestionSchema")

    # Test StreamEvent
    event = StreamEvent(
        type=StreamEventType.STREAM,
        data={"content": "Hello"},
    )
    sse = event.to_sse()
    assert "stream" in sse
    assert "Hello" in sse
    print("  ✓ StreamEvent")

    # Test StreamingTaskInput
    task_input = StreamingTaskInput(
        thread_id="thread-123",
        message_id="msg-456",
        agent_type="conversational",
        product="test",
        stream_key="stream:test",
        user_data={"user_id": "123"},
    )
    assert task_input.stream_key == "stream:test"
    print("  ✓ StreamingTaskInput")

    # Test StreamingTaskResult
    result = StreamingTaskResult(
        success=True,
        assistant_message_id="msg-789",
        content="Response content",
        tool_calls=[{"name": "test_tool"}],
    )
    assert result.success is True
    print("  ✓ StreamingTaskResult")

    # Test StreamChunk
    import time
    chunk = StreamChunk(
        type="stream",
        content="Hello",
        timestamp=time.time(),
    )
    redis_dict = chunk.to_dict()
    assert "type" in redis_dict
    assert redis_dict["content"] == "Hello"
    print("  ✓ StreamChunk")

    print("  All schema tests passed!")


async def test_utils():
    """Test utility functions."""
    print("\nTesting utils...")

    from synapse.streaming.utils import (
        format_stream_event,
        format_thread_created,
        format_user_message_created,
        format_stream_start,
        format_stream_chunk,
        format_stream_end,
        format_error,
        MessageBuffer,
        parse_redis_chunk,
    )
    from synapse.streaming.schemas import StreamEventType

    # Test formatters
    event = format_thread_created("thread-123")
    assert "thread_created" in event
    assert "thread-123" in event
    print("  ✓ format_thread_created")

    event = format_stream_chunk("Hello")
    assert "stream" in event
    assert "Hello" in event
    print("  ✓ format_stream_chunk")

    event = format_error("Something went wrong")
    assert "error" in event
    print("  ✓ format_error")

    # Test MessageBuffer
    buffer = MessageBuffer()
    buffer.append("Hello")
    buffer.append(" World")
    buffer.add_tool_call({"name": "test"})
    assert buffer.content == "Hello World"
    assert len(buffer.tool_calls) == 1
    buffer.clear()
    assert buffer.is_empty()
    print("  ✓ MessageBuffer")

    # Test parse_redis_chunk
    raw_data = {
        b"type": b"stream",
        b"content": b"Hello",
        b"data": b'{"key": "value"}',
    }
    parsed = parse_redis_chunk(raw_data)
    assert parsed["type"] == "stream"
    assert parsed["content"] == "Hello"
    assert parsed["data"]["key"] == "value"
    print("  ✓ parse_redis_chunk")

    print("  All utils tests passed!")


async def test_exceptions():
    """Test exception classes."""
    print("\nTesting exceptions...")

    from synapse.streaming.exceptions import (
        StreamingError,
        StreamingConnectionError,
        StreamingTimeoutError,
        WorkflowExecutionError,
        RedisStreamError,
        AgentExecutionError,
    )

    # Verify inheritance
    assert issubclass(StreamingConnectionError, StreamingError)
    assert issubclass(StreamingTimeoutError, StreamingError)
    assert issubclass(WorkflowExecutionError, StreamingError)
    assert issubclass(RedisStreamError, StreamingError)
    assert issubclass(AgentExecutionError, StreamingError)

    # Test instantiation
    try:
        raise RedisStreamError("Connection failed")
    except StreamingError as e:
        assert "Connection failed" in str(e)

    print("  ✓ All exception classes work correctly")


async def test_redis_client_protocol():
    """Test Redis client protocol compliance."""
    print("\nTesting RedisClientProtocol...")

    from synapse.streaming.redis_client import RedisClient, RedisClientProtocol

    # Check protocol compliance
    assert isinstance(RedisClient, type)

    # Verify methods exist
    client = RedisClient("redis://localhost:6379")
    assert hasattr(client, "connect")
    assert hasattr(client, "disconnect")
    assert hasattr(client, "get")
    assert hasattr(client, "set")
    assert hasattr(client, "xadd")
    assert hasattr(client, "xread")
    assert hasattr(client, "push_stream_chunk")

    print("  ✓ RedisClient implements required methods")


async def test_temporal_client_protocol():
    """Test Temporal client protocol compliance."""
    print("\nTesting TemporalClientProtocol...")

    from synapse.streaming.temporal.client import (
        TemporalClient,
        TemporalClientProtocol,
        StreamingWorkflowClient,
    )

    # Check classes exist and have required methods
    assert isinstance(TemporalClient, type)
    assert isinstance(StreamingWorkflowClient, type)

    client = TemporalClient("localhost:7233")
    assert hasattr(client, "connect")
    assert hasattr(client, "disconnect")

    print("  ✓ TemporalClient implements required methods")


async def test_mock_agent():
    """Test mock agent for streaming."""
    print("\nTesting mock agent...")

    from typing import Any, AsyncIterator, Dict, List, Optional
    from synapse import BaseAgent

    class MockChunk:
        def __init__(self, content: str):
            self.content = content

    class TestAgent(BaseAgent):
        name = "test"
        description = "Test agent"

        async def list_tools(self) -> List:
            return []

        async def create_agent(self) -> "TestAgent":
            return self

        async def run(self, input_data: Dict[str, Any]) -> AsyncIterator[Dict[str, Any]]:
            for word in ["Hello", " ", "World", "!"]:
                yield {
                    "event": "on_chat_model_stream",
                    "data": {"chunk": MockChunk(word)},
                }

        async def ainvoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
            return {"content": "Hello World!"}

    agent = TestAgent()
    await agent.create_agent()

    chunks = []
    async for event in agent.run({"messages": []}):
        if event.get("event") == "on_chat_model_stream":
            chunks.append(event["data"]["chunk"].content)

    result = "".join(chunks)
    assert result == "Hello World!"
    print(f"  ✓ Agent streaming: '{result}'")


async def test_imports():
    """Test all public imports work."""
    print("\nTesting public imports...")

    from synapse import (
        # Core
        Synapse,
        SynapseFactory,
        SynapseConfig,
        create_config,
        ConnectionHandler,
        BaseDAO,
        get_logger,
        # Chat
        Thread,
        ThreadMessage,
        ThreadService,
        CreateThreadRequest,
        CreateMessageRequest,
        # Agents
        BaseAgent,
        AgentRegistry,
        register_agent,
        ResponseHandler,
        # Tools
        BaseTool,
        tool,
        ToolRegistry,
        register_tool,
        # Streaming
        QuestionSchema,
        StreamEvent,
        StreamEventType,
        StreamingService,
        RedisClient,
        TemporalClient,
        StreamingWorkflowClient,
        StreamingWorkerRunner,
        create_streaming_worker,
        ThreadsHelper,
        StreamingError,
    )

    print("  ✓ All public imports successful")


async def test_config_and_factory():
    """Test configuration and factory classes."""
    print("\nTesting config and factory...")

    from synapse import SynapseConfig, SynapseFactory, Synapse, create_config

    # Test SynapseConfig
    config = SynapseConfig({
        "database_url": "postgresql+asyncpg://localhost/test",
        "redis_url": "redis://my-redis:6379",
        "temporal_host": "my-temporal:7233",
        "temporal_namespace": "production",
    })
    assert config.database_url == "postgresql+asyncpg://localhost/test"
    assert config.redis_url == "redis://my-redis:6379"
    assert config.temporal_host == "my-temporal:7233"
    assert config.temporal_namespace == "production"
    print("  ✓ SynapseConfig")

    # Test create_config helper
    config2 = create_config(
        database_url="postgresql+asyncpg://localhost/test2",
        redis_url="redis://other-redis:6379",
    )
    assert config2.database_url == "postgresql+asyncpg://localhost/test2"
    assert config2.redis_url == "redis://other-redis:6379"
    print("  ✓ create_config")

    # Test SynapseFactory
    factory = SynapseFactory({
        "database_url": "postgresql+asyncpg://localhost/test",
        "redis_url": "redis://localhost:6379",
    })
    assert factory.config.database_url == "postgresql+asyncpg://localhost/test"

    # Test factory methods exist
    assert hasattr(factory, "create_connection")
    assert hasattr(factory, "create_thread_service")
    assert hasattr(factory, "create_redis_client")
    assert hasattr(factory, "create_temporal_client")
    assert hasattr(factory, "create_streaming_service")
    print("  ✓ SynapseFactory")

    # Test Synapse class
    synapse = Synapse({
        "database_url": "postgresql+asyncpg://localhost/test",
        "redis_url": "redis://localhost:6379",
    })
    assert hasattr(synapse, "connect")
    assert hasattr(synapse, "disconnect")
    assert hasattr(synapse, "stream_chat")
    print("  ✓ Synapse class")

    # Test from_env
    factory_env = SynapseFactory.from_env()
    assert factory_env.config is not None
    print("  ✓ SynapseFactory.from_env")

    print("  All config/factory tests passed!")


async def main():
    """Run all validation tests."""
    print("=" * 60)
    print("Synapse Streaming Module - Quick Validation")
    print("=" * 60)
    print()

    try:
        await test_imports()
        await test_config_and_factory()
        await test_schemas()
        await test_utils()
        await test_exceptions()
        await test_redis_client_protocol()
        await test_temporal_client_protocol()
        await test_mock_agent()

        print()
        print("=" * 60)
        print("✓ ALL VALIDATION TESTS PASSED")
        print("=" * 60)

    except Exception as e:
        print()
        print("=" * 60)
        print(f"❌ VALIDATION FAILED: {e}")
        print("=" * 60)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
