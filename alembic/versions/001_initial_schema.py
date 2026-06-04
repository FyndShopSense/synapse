"""Initial schema for Synapse chat models.

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

Tables created:
- synapse_thread: Conversation threads
- synapse_thread_message: Messages within threads
- synapse_task: Tasks associated with threads
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create synapse_agent_type enum
    agent_type_enum = postgresql.ENUM(
        "analytics",
        "conversational",
        name="synapse_agent_type",
        create_type=False,
    )
    agent_type_enum.create(op.get_bind(), checkfirst=True)

    # Create synapse_message_role enum
    message_role_enum = postgresql.ENUM(
        "user",
        "assistant",
        "system",
        "tool",
        name="synapse_message_role",
        create_type=False,
    )
    message_role_enum.create(op.get_bind(), checkfirst=True)

    # Create synapse_thread table
    op.create_table(
        "synapse_thread",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        # Integer IDs
        sa.Column("user_id", sa.Integer(), nullable=True),
        sa.Column("org_id", sa.Integer(), nullable=True),
        # String IDs
        sa.Column("user_id_str", sa.String(), nullable=True),
        sa.Column("org_id_str", sa.String(), nullable=True),
        sa.Column("product", sa.String(), nullable=False),
        sa.Column("meta", sa.JSON(), nullable=True),
        sa.Column("last_message_id", sa.UUID(), nullable=True),
        sa.Column(
            "agent_type",
            postgresql.ENUM(
                "analytics", "conversational",
                name="synapse_agent_type",
                create_type=False
            ),
            nullable=True,
        ),
        sa.Column("user_email", sa.String(), nullable=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_synapse_thread_user_id", "synapse_thread", ["user_id"], unique=False)
    op.create_index("ix_synapse_thread_org_id", "synapse_thread", ["org_id"], unique=False)
    op.create_index("ix_synapse_thread_user_id_str", "synapse_thread", ["user_id_str"], unique=False)
    op.create_index("ix_synapse_thread_org_id_str", "synapse_thread", ["org_id_str"], unique=False)
    op.create_index("ix_synapse_thread_user_email", "synapse_thread", ["user_email"], unique=False)
    op.create_index(
        "ix_synapse_thread_user_org_product_updated",
        "synapse_thread",
        ["user_id", "org_id", "product", "updated_at"],
        unique=False,
    )

    # Create synapse_thread_message table
    op.create_table(
        "synapse_thread_message",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("thread_uuid", sa.UUID(), nullable=False),
        sa.Column("parent_message_id", sa.UUID(), nullable=True),
        sa.Column("content", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "role",
            postgresql.ENUM(
                "user", "assistant", "system", "tool",
                name="synapse_message_role",
                create_type=False
            ),
            nullable=False,
        ),
        sa.Column("prompt_details", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("images", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("user_query", sa.String(), nullable=True),
        sa.Column("meta_data", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_message_id"],
            ["synapse_thread_message.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["thread_uuid"],
            ["synapse_thread.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_synapse_thread_message_thread_uuid",
        "synapse_thread_message",
        ["thread_uuid"],
        unique=False
    )

    # Create synapse_task table
    op.create_table(
        "synapse_task",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("thread_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["thread_id"],
            ["synapse_thread.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_synapse_task_thread_id", "synapse_task", ["thread_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_synapse_task_thread_id", table_name="synapse_task")
    op.drop_table("synapse_task")

    op.drop_index("ix_synapse_thread_message_thread_uuid", table_name="synapse_thread_message")
    op.drop_table("synapse_thread_message")

    op.drop_index("ix_synapse_thread_user_org_product_updated", table_name="synapse_thread")
    op.drop_index("ix_synapse_thread_user_email", table_name="synapse_thread")
    op.drop_index("ix_synapse_thread_org_id", table_name="synapse_thread")
    op.drop_index("ix_synapse_thread_user_id", table_name="synapse_thread")
    op.drop_index("ix_synapse_thread_org_id_str", table_name="synapse_thread")
    op.drop_index("ix_synapse_thread_user_id_str", table_name="synapse_thread")
    op.drop_table("synapse_thread")

    # Drop enums
    op.execute("DROP TYPE IF EXISTS synapse_message_role")
    op.execute("DROP TYPE IF EXISTS synapse_agent_type")
