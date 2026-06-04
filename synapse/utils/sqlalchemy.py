"""
SQLAlchemy utilities for Synapse library.

Provides base classes, mixins, and helper functions for database models.
"""

import time
from datetime import datetime
from typing import Optional
from urllib.parse import urlparse, urlunparse

from sqlalchemy import Column, BigInteger, DateTime
from sqlalchemy.orm import declarative_mixin, Mapped, declarative_base

UTC_TIME_ZONE = "UTC"


def get_current_time(time_zone: str = UTC_TIME_ZONE) -> datetime:
    """
    Get current time in specified timezone.

    Args:
        time_zone: Timezone name (default: UTC)

    Returns:
        Current datetime in specified timezone
    """
    try:
        from pytz import timezone
        return datetime.now(timezone(time_zone))
    except ImportError:
        return datetime.utcnow()


def async_db_url(db_url: str) -> str:
    """
    Convert a database URL to async format.

    Args:
        db_url: Standard PostgreSQL database URL

    Returns:
        Async-compatible database URL using asyncpg
    """
    parsed_url = urlparse(db_url)
    new_scheme = "postgresql+asyncpg"
    netloc = f"{parsed_url.username}:{parsed_url.password}@{parsed_url.hostname}:{parsed_url.port}"
    updated_db_url = urlunparse((new_scheme, netloc, parsed_url.path, "", "", ""))
    return updated_db_url


@declarative_mixin
class EpochTimestampMixin:
    """
    Mixin to store timestamps as Unix epoch integers.

    Efficient for indexing and sorting operations.
    """

    created_at: Mapped[int] = Column(
        BigInteger,
        default=lambda: int(time.time()),
        nullable=False,
        index=True
    )
    updated_at: Mapped[int] = Column(
        BigInteger,
        default=lambda: int(time.time()),
        onupdate=lambda: int(time.time()),
        nullable=False,
        index=True,
    )


@declarative_mixin
class TimestampMixin:
    """
    Mixin to store timestamps as datetime objects.

    Useful when human-readable timestamps are preferred.
    """

    created_at: Mapped[datetime] = Column(
        DateTime(timezone=True),
        default=get_current_time
    )
    updated_at: Mapped[datetime] = Column(
        DateTime(timezone=True),
        default=get_current_time,
        onupdate=get_current_time
    )


Base = declarative_base()
