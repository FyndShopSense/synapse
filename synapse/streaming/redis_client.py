"""
Redis client for streaming operations.

Provides Redis Streams support for streaming chunks.
"""

import json
import time
from typing import Any, Dict, List, Optional, Protocol, Tuple, runtime_checkable

import redis.asyncio as redis

from synapse.core.logging import get_logger
from synapse.streaming.exceptions import RedisStreamError

logger = get_logger(__name__)


@runtime_checkable
class RedisClientProtocol(Protocol):
    """Protocol for Redis client implementations."""

    async def connect(self) -> None:
        """Establish connection to Redis."""
        ...

    async def disconnect(self) -> None:
        """Close Redis connection."""
        ...

    async def get(self, key: str) -> Optional[str]:
        """Get a value by key."""
        ...

    async def set(
        self,
        key: str,
        value: str,
        expire: Optional[int] = None
    ) -> bool:
        """Set a value with optional expiration."""
        ...

    async def delete(self, key: str) -> bool:
        """Delete a key."""
        ...

    async def xadd(
        self,
        stream_key: str,
        fields: Dict[str, str],
        maxlen: Optional[int] = None
    ) -> str:
        """Add entry to a Redis Stream."""
        ...

    async def xread(
        self,
        streams: Dict[str, str],
        count: Optional[int] = None,
        block: Optional[int] = None
    ) -> List[Tuple[str, List[Tuple[str, Dict[bytes, bytes]]]]]:
        """Read from Redis Streams."""
        ...

    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration on a key."""
        ...


class RedisClient:
    """
    Redis client with streaming support.

    Implements RedisClientProtocol for plug-and-play usage.
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379",
        db: int = 0,
        decode_responses: bool = False,
    ):
        """
        Initialize Redis client.

        Args:
            url: Redis connection URL
            db: Database number
            decode_responses: Whether to decode bytes to strings
        """
        self.url = url
        self.db = db
        self.decode_responses = decode_responses
        self._client: Optional[redis.Redis] = None
        self._connection: Optional[redis.Redis] = None

    async def connect(self) -> None:
        """Establish connection to Redis."""
        if self._client is None:
            self._client = redis.from_url(
                self.url,
                db=self.db,
                decode_responses=self.decode_responses,
            )
            logger.info("redis_connected", url=self.url)

    async def disconnect(self) -> None:
        """Close Redis connection."""
        if self._client:
            await self._client.aclose()
            self._client = None
            logger.info("redis_disconnected")
        if self._connection:
            await self._connection.aclose()
            self._connection = None

    @property
    def client(self) -> redis.Redis:
        """Get Redis client, raising if not connected."""
        if self._client is None:
            raise RedisStreamError("Redis client not connected")
        return self._client

    async def get(self, key: str) -> Optional[str]:
        """Get a value by key."""
        result = await self.client.get(key)
        if result is not None and isinstance(result, bytes):
            return result.decode()
        return result

    async def set(
        self,
        key: str,
        value: str,
        expire: Optional[int] = None
    ) -> bool:
        """Set a value with optional expiration in seconds."""
        if expire:
            return await self.client.setex(key, expire, value)
        return await self.client.set(key, value)

    async def delete(self, key: str) -> bool:
        """Delete a key."""
        return await self.client.delete(key) > 0

    async def expire(self, key: str, seconds: int) -> bool:
        """Set expiration on a key."""
        return await self.client.expire(key, seconds)

    async def xadd(
        self,
        stream_key: str,
        fields: Dict[str, str],
        maxlen: Optional[int] = None
    ) -> str:
        """
        Add entry to a Redis Stream.

        Args:
            stream_key: Stream key name
            fields: Dictionary of field-value pairs
            maxlen: Optional max stream length (approximate)

        Returns:
            Entry ID
        """
        return await self.client.xadd(
            stream_key,
            fields,
            maxlen=maxlen,
            approximate=True if maxlen else False,
        )

    async def xread(
        self,
        streams: Dict[str, str],
        count: Optional[int] = None,
        block: Optional[int] = None
    ) -> List[Tuple[str, List[Tuple[str, Dict[bytes, bytes]]]]]:
        """
        Read from Redis Streams.

        Args:
            streams: Dict of stream_key -> last_id
            count: Max entries to read per stream
            block: Block timeout in milliseconds (0 = forever)

        Returns:
            List of (stream_name, [(entry_id, fields), ...])
        """
        return await self.client.xread(
            streams,
            count=count,
            block=block,
        ) or []

    async def xadd_direct(
        self,
        stream_key: str,
        fields: Dict[str, str],
        maxlen: Optional[int] = None
    ) -> str:
        """
        Add entry using persistent connection for streaming.

        Uses a dedicated connection to avoid connection pool issues
        during high-frequency streaming operations.
        """
        if self._connection is None:
            self._connection = redis.from_url(
                self.url,
                db=self.db,
                decode_responses=False,
            )
        return await self._connection.xadd(
            stream_key,
            fields,
            maxlen=maxlen,
            approximate=True if maxlen else False,
        )

    async def xread_direct(
        self,
        streams: Dict[str, str],
        count: Optional[int] = None,
        block: Optional[int] = None
    ) -> List[Tuple[str, List[Tuple[str, Dict[bytes, bytes]]]]]:
        """
        Read using persistent connection for streaming.

        Uses a dedicated connection for continuous stream reading.
        """
        if self._connection is None:
            self._connection = redis.from_url(
                self.url,
                db=self.db,
                decode_responses=False,
            )
        return await self._connection.xread(
            streams,
            count=count,
            block=block,
        ) or []

    async def push_stream_chunk(
        self,
        stream_key: str,
        chunk_type: str,
        content: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None,
        maxlen: int = 10000,
    ) -> str:
        """
        Push a streaming chunk to Redis Stream.

        Convenience method for streaming operations.

        Args:
            stream_key: Stream key name
            chunk_type: Type of chunk (stream, tool_start, etc.)
            content: Text content (for stream chunks)
            data: Structured data (for tool/event chunks)
            maxlen: Max stream length

        Returns:
            Entry ID
        """
        fields = {
            "type": chunk_type,
            "timestamp": str(time.time()),
        }
        if content is not None:
            fields["content"] = content
        if data is not None:
            fields["data"] = json.dumps(data)

        return await self.xadd_direct(stream_key, fields, maxlen=maxlen)

    async def __aenter__(self) -> "RedisClient":
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.disconnect()
