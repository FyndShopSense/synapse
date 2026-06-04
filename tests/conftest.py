"""
Pytest configuration and fixtures for Synapse tests.
"""

import os
import sys
import asyncio
from typing import AsyncGenerator, Generator

import pytest

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def database_url() -> str:
    """Get database URL from environment."""
    return os.environ.get(
        "DATABASE_URL",
        "postgresql+asyncpg://postgres:postgres@localhost:5432/synapse_test"
    )


@pytest.fixture
def redis_url() -> str:
    """Get Redis URL from environment."""
    return os.environ.get("REDIS_URL", "redis://localhost:6379")


@pytest.fixture
def temporal_host() -> str:
    """Get Temporal host from environment."""
    return os.environ.get("TEMPORAL_HOST", "localhost:7233")


@pytest.fixture
def synapse_config(database_url: str):
    """Create Synapse configuration."""
    from synapse import SynapseConfig
    return SynapseConfig({
        "database_url": database_url,
        "model_name": "test-model",
    })


@pytest.fixture
async def connection_handler(synapse_config):
    """Create database connection handler."""
    from synapse import ConnectionHandler
    async with ConnectionHandler(synapse_config) as conn:
        yield conn


@pytest.fixture
async def thread_service(connection_handler):
    """Create thread service."""
    from synapse import ThreadService
    return ThreadService(connection_handler)


@pytest.fixture
async def redis_client(redis_url: str):
    """Create and connect Redis client."""
    from synapse import RedisClient
    client = RedisClient(redis_url)
    await client.connect()
    yield client
    await client.disconnect()
