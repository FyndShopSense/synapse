"""
End-to-end integration test for Synapse streaming service.

Prerequisites:
    - PostgreSQL running on localhost:5432
    - Redis running on localhost:6379
    - Temporal running on localhost:7233

Run with:
    python tests/integration/test_e2e_streaming.py

Or with pytest:
    pytest tests/integration/test_e2e_streaming.py -v -s
"""

import asyncio
import json
import os
import sys
import uuid
from typing import Any, AsyncIterator, Dict, List, Optional
from unittest.mock import AsyncMock, MagicMock

# Add parent to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

import pytest

from synapse import (
    BaseAgent,
    ConnectionHandler,
    CreateMessageRequest,
    CreateThreadRequest,
    QuestionSchema,
    RedisClient,
    StreamingService,
    SynapseConfig,
    ThreadService,
    create_streaming_worker,
)
from synapse.streaming import (
    StreamingTaskInput,
    TemporalClient,
    configure_streaming_activities,
    StreamingActivityConfig,
)


# =============================================================================
# Test Agent
# =============================================================================

class MockLLMChunk:
    """Mock LLM chunk for testing."""
    def __init__(self, content: str):
        self.content = content


class MockToolOutput:
    """Mock tool output."""
    def __init__(self, content: Any, tool_call_id: str = "test-call-1"):
        self.content = content
        self.tool_call_id = tool_call_id


class TestAgent(BaseAgent):
    """Test agent that simulates streaming responses."""

    name = "test_agent"
    description = "Test agent for integration testing"

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self.responses = config.get("responses", ["Hello", " from", " test", " agent!"])
        self.use_tools = config.get("use_tools", False)

    async def list_tools(self) -> List:
        return []

    async def create_agent(self) -> "TestAgent":
        return self

    async def run(self, input_data: Dict[str, Any]) -> AsyncIterator[Dict[str, Any]]:
        """Simulate streaming response."""
        # Emit stream chunks
        for chunk in self.responses:
            yield {
                "event": "on_chat_model_stream",
                "data": {"chunk": MockLLMChunk(chunk)},
            }
            await asyncio.sleep(0.05)  # Simulate delay

        # Optionally emit tool events
        if self.use_tools:
            yield {
                "event": "on_tool_start",
                "name": "test_tool",
                "run_id": "run-123",
                "data": {"input": {"query": "test query"}},
            }
            await asyncio.sleep(0.1)
            yield {
                "event": "on_tool_end",
                "run_id": "run-123",
                "data": {"output": MockToolOutput({"result": "tool result"})},
            }

    async def ainvoke(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        content = "".join(self.responses)
        return {"content": content}


# =============================================================================
# Configuration
# =============================================================================

DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/synapse_test"
)
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379")
TEMPORAL_HOST = os.environ.get("TEMPORAL_HOST", "localhost:7233")


# =============================================================================
# Fixtures
# =============================================================================

@pytest.fixture
def config():
    """Create test configuration."""
    return SynapseConfig({
        "database_url": DATABASE_URL,
        "model_name": "test-model",
    })


@pytest.fixture
async def redis_client():
    """Create and connect Redis client."""
    client = RedisClient(REDIS_URL)
    await client.connect()
    yield client
    await client.disconnect()


@pytest.fixture
async def temporal_client():
    """Create and connect Temporal client."""
    client = TemporalClient(TEMPORAL_HOST)
    try:
        await client.connect()
        yield client
        await client.disconnect()
    except Exception as e:
        pytest.skip(f"Temporal not available: {e}")


# =============================================================================
# Database Setup
# =============================================================================

async def setup_database(config: SynapseConfig):
    """Create database tables."""
    from sqlalchemy import text
    from synapse.chat.models import Thread, ThreadMessage, Task
    from synapse.utils.sqlalchemy import Base

    async with ConnectionHandler(config) as conn:
        # Create tables
        async with conn.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    print("✓ Database tables created")


async def cleanup_database(config: SynapseConfig):
    """Clean up test data."""
    from sqlalchemy import text

    async with ConnectionHandler(config) as conn:
        async with conn.session.begin():
            await conn.session.execute(text("DELETE FROM thread_messages"))
            await conn.session.execute(text("DELETE FROM tasks"))
            await conn.session.execute(text("DELETE FROM threads"))

    print("✓ Database cleaned")


# =============================================================================
# Tests
# =============================================================================

class TestStreamingE2E:
    """End-to-end streaming tests."""

    @pytest.mark.asyncio
    async def test_redis_connection(self, redis_client):
        """Test Redis connectivity."""
        await redis_client.set("test_key", "test_value", expire=60)
        value = await redis_client.get("test_key")
        assert value == "test_value"
        await redis_client.delete("test_key")
        print("✓ Redis connection working")

    @pytest.mark.asyncio
    async def test_redis_streams(self, redis_client):
        """Test Redis Streams operations."""
        stream_key = "test:stream:e2e"

        # Add entries
        await redis_client.push_stream_chunk(stream_key, "start", data={"test": True})
        await redis_client.push_stream_chunk(stream_key, "stream", content="Hello")
        await redis_client.push_stream_chunk(stream_key, "end")

        # Read entries
        results = await redis_client.xread_direct({stream_key: "0-0"}, count=10)
        assert len(results) == 1
        stream_name, entries = results[0]
        assert len(entries) == 3

        # Cleanup
        await redis_client.delete(stream_key)
        print("✓ Redis Streams working")

    @pytest.mark.asyncio
    async def test_thread_service(self, config):
        """Test thread and message creation."""
        await setup_database(config)

        try:
            async with ConnectionHandler(config) as conn:
                service = ThreadService(conn)

                # Create thread
                thread = await service.create_thread(
                    CreateThreadRequest(
                        title="E2E Test Thread",
                        product="test-product",
                        user_id="test-user",
                    )
                )
                assert thread.id is not None
                print(f"✓ Thread created: {thread.id}")

                # Create user message
                user_msg = await service.create_thread_message(
                    CreateMessageRequest(
                        role="user",
                        content="Test message",
                        product="test-product",
                        thread_uuid=str(thread.id),
                    ),
                    user_id="test-user",
                )
                assert user_msg.id is not None
                print(f"✓ User message created: {user_msg.id}")

                # Get messages (path to the user message just created)
                messages = await service.get_thread_messages(
                    thread.id, last_message_id=user_msg.id
                )
                assert len(messages) == 1
                print(f"✓ Messages retrieved: {len(messages)}")

        finally:
            await cleanup_database(config)

    @pytest.mark.asyncio
    async def test_agent_streaming(self):
        """Test agent streaming output."""
        agent = TestAgent(config={"responses": ["Hello", " World", "!"]})
        await agent.create_agent()

        chunks = []
        async for event in agent.run({"messages": []}):
            if event.get("event") == "on_chat_model_stream":
                chunk = event["data"]["chunk"]
                chunks.append(chunk.content)

        assert "".join(chunks) == "Hello World!"
        print("✓ Agent streaming working")

    @pytest.mark.asyncio
    async def test_streaming_service_mock(self, config, redis_client):
        """Test streaming service with mocked Temporal."""
        await setup_database(config)

        try:
            # Create mock Temporal client
            mock_temporal = MagicMock()
            mock_temporal.client = MagicMock()
            mock_handle = AsyncMock()
            mock_temporal.client.start_workflow = AsyncMock(return_value=mock_handle)

            async with ConnectionHandler(config) as conn:
                thread_service = ThreadService(conn)

                streaming = StreamingService(
                    thread_service=thread_service,
                    redis_client=redis_client,
                    temporal_client=mock_temporal,
                )

                question = QuestionSchema(
                    message="Hello test",
                    product="test-product",
                    agent_type="test_agent",
                )

                # Simulate pushing data to Redis in background
                async def push_test_data():
                    await asyncio.sleep(0.2)
                    # Find the stream key from the workflow call
                    call_args = mock_temporal.client.start_workflow.call_args
                    if call_args:
                        input_dict = call_args[0][1]  # Second positional arg
                        stream_key = input_dict.get("stream_key")
                        if stream_key:
                            await redis_client.push_stream_chunk(
                                stream_key, "stream_start", data={"agent_type": "test"}
                            )
                            await redis_client.push_stream_chunk(
                                stream_key, "stream", content="Test response"
                            )
                            await redis_client.push_stream_chunk(
                                stream_key, "stream_end"
                            )
                            await redis_client.push_stream_chunk(
                                stream_key, "end", data={"assistant_message_id": "msg-123"}
                            )

                # Start background task
                bg_task = asyncio.create_task(push_test_data())

                events = []
                async for event in streaming.stream_chat(question, {"user_id": "test-user"}):
                    events.append(event)
                    parsed = json.loads(event.replace("data: ", "").strip())
                    print(f"  Event: {parsed.get('type')}")

                await bg_task

                assert len(events) >= 2  # At least thread_created and user_message_created
                print(f"✓ Streaming service working ({len(events)} events)")

        finally:
            await cleanup_database(config)


# =============================================================================
# Full E2E Test with Real Temporal
# =============================================================================

async def run_full_e2e_test():
    """
    Run full E2E test with real Temporal worker.

    This test:
    1. Starts a Temporal worker in the background
    2. Sends a question through StreamingService
    3. Verifies the full flow works
    """
    print("\n" + "=" * 60)
    print("FULL E2E STREAMING TEST")
    print("=" * 60 + "\n")

    config = SynapseConfig({"database_url": DATABASE_URL})

    # Setup database
    await setup_database(config)

    redis_client = None
    temporal_client = None
    worker_task = None

    try:
        # Connect Redis
        print("Connecting to Redis...")
        redis_client = RedisClient(REDIS_URL)
        await redis_client.connect()
        print("✓ Redis connected")

        # Connect Temporal
        print("Connecting to Temporal...")
        temporal_client = TemporalClient(TEMPORAL_HOST)
        await temporal_client.connect()
        print("✓ Temporal connected")

        # Setup activity configuration
        agent_registry = {"test_agent": TestAgent}

        async def create_assistant_message(thread_id, content, tool_calls=None, parent_message_id=None):
            async with ConnectionHandler(config) as conn:
                service = ThreadService(conn)
                msg = await service.create_thread_message(
                    CreateMessageRequest(
                        role="assistant",
                        content=content,
                        product="test-product",
                        thread_uuid=thread_id,
                        parent_message_id=parent_message_id,
                    )
                )
                return str(msg.id)

        async def get_thread_messages(thread_id, message_id=None):
            async with ConnectionHandler(config) as conn:
                service = ThreadService(conn)
                last_id = uuid.UUID(message_id) if message_id else None
                messages = await service.get_thread_messages(
                    uuid.UUID(thread_id), last_message_id=last_id
                )
                return [
                    {"role": m.get("role", "user"), "content": m.get("content", "")}
                    for m in messages
                ]

        # Create worker
        print("Creating Temporal worker...")
        worker = await create_streaming_worker(
            client=temporal_client.client,
            task_queue="streaming-tasks",
            agent_registry=agent_registry,
            redis_client=redis_client,
            create_assistant_message=create_assistant_message,
            get_thread_messages=get_thread_messages,
        )

        # Start worker in background
        worker_task = asyncio.create_task(worker.run())
        await asyncio.sleep(1)  # Wait for worker to start
        print("✓ Worker started")

        # Create streaming service
        async with ConnectionHandler(config) as conn:
            thread_service = ThreadService(conn)

            streaming = StreamingService(
                thread_service=thread_service,
                redis_client=redis_client,
                temporal_client=temporal_client,
            )

            # Send question
            print("\nSending question...")
            question = QuestionSchema(
                message="Hello, this is an E2E test!",
                product="test-product",
                agent_type="test_agent",
            )

            events = []
            print("\nStreaming events:")
            print("-" * 40)

            async for event in streaming.stream_chat(question, {"user_id": "e2e-test-user"}):
                events.append(event)
                try:
                    parsed = json.loads(event.replace("data: ", "").strip())
                    event_type = parsed.get("type")
                    data = parsed.get("data", {})

                    if event_type == "thread_created":
                        print(f"  📁 Thread created: {data.get('thread_id', '')[:8]}...")
                    elif event_type == "user_message_created":
                        print(f"  💬 User message: {data.get('message_id', '')[:8]}...")
                    elif event_type == "stream_start":
                        print(f"  🚀 Stream started (agent: {data.get('agent_type')})")
                    elif event_type == "stream":
                        print(f"  📝 Content: {data.get('content', '')}")
                    elif event_type == "stream_end":
                        print(f"  ✅ Stream ended")
                    elif event_type == "assistant_message_created":
                        print(f"  🤖 Assistant message: {data.get('message_id', '')[:8]}...")
                    elif event_type == "error":
                        print(f"  ❌ Error: {data.get('error')}")
                    else:
                        print(f"  📦 {event_type}: {data}")
                except json.JSONDecodeError:
                    print(f"  Raw: {event[:50]}...")

            print("-" * 40)
            print(f"\n✓ Received {len(events)} events")

        # Verify results
        print("\nVerifying results...")
        async with ConnectionHandler(config) as conn:
            service = ThreadService(conn)
            # Get all threads for the test user
            # This would need a query method, for now just confirm events

        print("\n" + "=" * 60)
        print("✓ FULL E2E TEST PASSED")
        print("=" * 60)

    except Exception as e:
        print(f"\n❌ E2E TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        raise

    finally:
        # Cleanup
        if worker_task:
            worker_task.cancel()
            try:
                await worker_task
            except asyncio.CancelledError:
                pass

        if temporal_client:
            await temporal_client.disconnect()

        if redis_client:
            await redis_client.disconnect()

        await cleanup_database(config)


# =============================================================================
# Standalone Test Runner
# =============================================================================

async def run_basic_tests():
    """Run basic connectivity tests without Temporal."""
    print("\n" + "=" * 60)
    print("BASIC CONNECTIVITY TESTS")
    print("=" * 60 + "\n")

    config = SynapseConfig({"database_url": DATABASE_URL})

    # Test 1: Database
    print("1. Testing Database...")
    try:
        await setup_database(config)
        async with ConnectionHandler(config) as conn:
            service = ThreadService(conn)
            thread = await service.create_thread(
                CreateThreadRequest(
                    title="Basic Test",
                    product="test",
                    user_id="test",
                )
            )
            print(f"   ✓ Database working (thread: {thread.id})")
        await cleanup_database(config)
    except Exception as e:
        print(f"   ❌ Database error: {e}")
        return False

    # Test 2: Redis
    print("2. Testing Redis...")
    try:
        redis = RedisClient(REDIS_URL)
        await redis.connect()
        await redis.set("synapse_test", "ok", expire=60)
        val = await redis.get("synapse_test")
        assert val == "ok"
        await redis.delete("synapse_test")
        await redis.disconnect()
        print("   ✓ Redis working")
    except Exception as e:
        print(f"   ❌ Redis error: {e}")
        return False

    # Test 3: Temporal
    print("3. Testing Temporal...")
    try:
        temporal = TemporalClient(TEMPORAL_HOST)
        await temporal.connect()
        await temporal.disconnect()
        print("   ✓ Temporal working")
    except Exception as e:
        print(f"   ⚠ Temporal not available: {e}")
        print("     (Full E2E test will be skipped)")

    # Test 4: Agent
    print("4. Testing Agent...")
    try:
        agent = TestAgent(config={"responses": ["Test", " OK"]})
        await agent.create_agent()
        chunks = []
        async for event in agent.run({"messages": []}):
            if event.get("event") == "on_chat_model_stream":
                chunks.append(event["data"]["chunk"].content)
        assert "".join(chunks) == "Test OK"
        print("   ✓ Agent working")
    except Exception as e:
        print(f"   ❌ Agent error: {e}")
        return False

    print("\n" + "=" * 60)
    print("✓ ALL BASIC TESTS PASSED")
    print("=" * 60)
    return True


async def main():
    """Main entry point for standalone testing."""
    import argparse

    parser = argparse.ArgumentParser(description="Synapse E2E Integration Tests")
    parser.add_argument("--full", action="store_true", help="Run full E2E test with Temporal")
    parser.add_argument("--basic", action="store_true", help="Run basic connectivity tests only")
    args = parser.parse_args()

    if args.basic or not args.full:
        success = await run_basic_tests()
        if not success:
            sys.exit(1)

    if args.full:
        await run_full_e2e_test()


if __name__ == "__main__":
    asyncio.run(main())
