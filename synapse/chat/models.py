"""
SQLAlchemy models for Synapse Chat module.

Provides SynapseThread, SynapseThreadMessage, and SynapseTask models.
All models are prefixed with 'Synapse' to avoid naming conflicts.
"""

from enum import Enum
from typing import List, Optional
from uuid import UUID

from sqlalchemy import (
    Column,
    String,
    ForeignKey,
    Enum as SQLEnum,
    JSON,
    Index,
    UUID as SQLUUID,
    Integer,
    Boolean,
)
from sqlalchemy.dialects.postgresql import JSONB, ARRAY
from sqlalchemy.orm import relationship, Mapped

from synapse.utils.sqlalchemy import Base, EpochTimestampMixin


class SynapseAgentType(str, Enum):
    """Type of agent handling the thread."""
    ANALYTICS = "analytics"
    CONVERSATIONAL = "conversational"


class SynapseMessageRole(str, Enum):
    """Role of the message sender."""
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
    TOOL = "tool"


class SynapseTaskStatus(str, Enum):
    """Status of a task."""
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    STOPPED = "stopped"
    CANCELLED = "cancelled"


class SynapseThread(Base, EpochTimestampMixin):
    """
    Represents a conversation thread.

    A thread contains multiple messages and can be associated with
    a specific user, organization, and product.

    Supports both integer and string IDs for flexibility:
    - user_id / org_id: Integer IDs
    - user_id_str / org_id_str: String IDs
    """
    __tablename__ = "synapse_thread"

    id: Mapped[UUID] = Column(SQLUUID(as_uuid=True), primary_key=True)
    title: Mapped[Optional[str]] = Column(String, nullable=True)
    # Integer IDs
    user_id: Mapped[Optional[int]] = Column(Integer, nullable=True, index=True)
    org_id: Mapped[Optional[int]] = Column(Integer, nullable=True, index=True)
    # String IDs
    user_id_str: Mapped[Optional[str]] = Column(String, nullable=True, index=True)
    org_id_str: Mapped[Optional[str]] = Column(String, nullable=True, index=True)
    product: Mapped[str] = Column(String, nullable=False)
    meta: Mapped[Optional[dict]] = Column(JSON, default={})
    last_message_id: Mapped[Optional[UUID]] = Column(SQLUUID(as_uuid=True), nullable=True)
    agent_type: Mapped[Optional[SynapseAgentType]] = Column(
        SQLEnum(SynapseAgentType, name="synapse_agent_type"),
        nullable=True
    )
    user_email: Mapped[Optional[str]] = Column(String, nullable=True, index=True)

    messages: Mapped[List["SynapseThreadMessage"]] = relationship(
        "SynapseThreadMessage",
        back_populates="thread",
        cascade="all, delete-orphan"
    )
    tasks: Mapped[List["SynapseTask"]] = relationship(
        "SynapseTask",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

    __table_args__ = (
        Index(
            "ix_synapse_thread_user_org_product_updated",
            "user_id", "org_id", "product", "updated_at"
        ),
    )


class SynapseThreadMessage(Base, EpochTimestampMixin):
    """
    Represents a message within a thread.

    Messages can be from users, assistants, or tools.
    They support branching through parent_message_id.
    """
    __tablename__ = "synapse_thread_message"

    id: Mapped[UUID] = Column(SQLUUID(as_uuid=True), primary_key=True)
    thread_uuid: Mapped[UUID] = Column(
        SQLUUID(as_uuid=True),
        ForeignKey("synapse_thread.id", ondelete="CASCADE"),
        index=True
    )
    parent_message_id: Mapped[Optional[UUID]] = Column(
        SQLUUID(as_uuid=True),
        ForeignKey("synapse_thread_message.id", ondelete="CASCADE"),
        nullable=True,
    )
    content: Mapped[Optional[dict]] = Column(JSONB, nullable=True)
    role: Mapped[SynapseMessageRole] = Column(
        SQLEnum(SynapseMessageRole, name="synapse_message_role")
    )
    prompt_details: Mapped[Optional[dict]] = Column(JSONB, default={})
    images: Mapped[Optional[list]] = Column(JSONB, default=[], nullable=True)
    user_query: Mapped[Optional[str]] = Column(String, nullable=True)
    meta_data: Mapped[Optional[dict]] = Column(JSONB, nullable=True, default={})

    thread: Mapped["SynapseThread"] = relationship("SynapseThread", back_populates="messages")


class SynapseTask(Base, EpochTimestampMixin):
    """
    Represents a task associated with a thread.

    Tasks track the execution status of operations within a thread.
    """
    __tablename__ = "synapse_task"

    id: Mapped[UUID] = Column(SQLUUID(as_uuid=True), primary_key=True)
    thread_id: Mapped[UUID] = Column(
        SQLUUID(as_uuid=True),
        ForeignKey("synapse_thread.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )
    status: Mapped[str] = Column(String, nullable=False, default=SynapseTaskStatus.PENDING.value)


# Aliases for backward compatibility (deprecated, use prefixed names)
Thread = SynapseThread
ThreadMessage = SynapseThreadMessage
Task = SynapseTask
AgentType = SynapseAgentType
MessageRole = SynapseMessageRole
TaskStatus = SynapseTaskStatus
