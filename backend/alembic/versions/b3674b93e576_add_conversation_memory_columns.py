"""add conversation memory columns

Revision ID: b3674b93e576
Revises: cf457531cfbf
Create Date: 2026-12-04 16:59:24.340034

"""
from typing import Sequence, Union
from sqlalchemy.dialects import postgresql
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b3674b93e576'
down_revision: Union[str, Sequence[str], None] = 'cf457531cfbf'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("conversations", sa.Column("title", sa.String(length=100), nullable=True))
    op.add_column(
        "conversations",
        sa.Column("message_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "conversations",
        sa.Column(
            "context", postgresql.JSONB(astext_type=sa.Text()), nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "conversations",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    # Count the messages that already exist
    op.execute(
        "UPDATE conversations SET message_count = "
        "(SELECT COUNT(*) FROM messages WHERE messages.conversation_id = conversations.id)"
    )
    op.create_index("ix_conversations_user_updated", "conversations", ["user_id", "updated_at"])


def downgrade() -> None:
    op.drop_index("ix_conversations_user_updated", table_name="conversations")
    for column in ("updated_at", "context", "message_count", "title"):
        op.drop_column("conversations", column)