"""
Database connection handling for Synapse library.

Provides async database connection management with SQLAlchemy.
"""

from typing import Optional
from urllib.parse import urlparse, urlunparse

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from synapse.core.config import SynapseConfig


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


class ConnectionHandler:
    """
    Handles database connections and session management.

    Provides async session management for SQLAlchemy operations.
    """

    def __init__(
        self,
        config: Optional[SynapseConfig] = None,
        database_url: Optional[str] = None,
        session: Optional[AsyncSession] = None,
    ):
        """
        Initialize ConnectionHandler.

        Args:
            config: SynapseConfig instance
            database_url: Direct database URL (overrides config)
            session: Existing AsyncSession to use
        """
        self._session = session
        self._engine = None
        self._session_factory = None

        if database_url:
            self._database_url = database_url
        elif config and config.database_url:
            self._database_url = config.database_url
        else:
            self._database_url = None

    @property
    def session(self) -> Optional[AsyncSession]:
        """Get the current database session."""
        return self._session

    async def create_session(self) -> AsyncSession:
        """
        Create a new database session.

        Returns:
            New AsyncSession instance

        Raises:
            ValueError: If no database URL is configured
        """
        if not self._database_url:
            raise ValueError("No database URL configured")

        if self._engine is None:
            db_url = self._database_url
            if not db_url.startswith("postgresql+asyncpg"):
                db_url = async_db_url(db_url)

            self._engine = create_async_engine(
                db_url,
                echo=False,
                pool_pre_ping=True,
            )
            self._session_factory = async_sessionmaker(
                self._engine,
                class_=AsyncSession,
                expire_on_commit=False,
            )

        self._session = self._session_factory()
        return self._session

    async def close(self) -> None:
        """Close the current session and engine."""
        if self._session:
            await self._session.close()
            self._session = None

        if self._engine:
            await self._engine.dispose()
            self._engine = None

    async def commit(self) -> None:
        """Commit the current transaction."""
        if self._session:
            await self._session.commit()

    async def rollback(self) -> None:
        """Rollback the current transaction."""
        if self._session:
            await self._session.rollback()

    async def __aenter__(self) -> "ConnectionHandler":
        """Async context manager entry."""
        await self.create_session()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        if exc_type:
            await self.rollback()
        else:
            await self.commit()
        await self.close()
