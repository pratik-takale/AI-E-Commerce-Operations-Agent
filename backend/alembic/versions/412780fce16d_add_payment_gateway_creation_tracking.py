"""add payment gateway creation tracking

Revision ID: 412780fce16d
Revises: 566c18247dab
Create Date: 2026-12-09 21:12:31.099056

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '412780fce16d'
down_revision: Union[str, Sequence[str], None] = '566c18247dab'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "payments",
        sa.Column(
            "gateway_creation_started_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )

    op.add_column(
        "payments",
        sa.Column(
            "gateway_creation_state",
            sa.String(length=20),
            nullable=True,
        ),
    )


def downgrade() -> None:
    op.drop_column(
        "payments",
        "gateway_creation_state",
    )

    op.drop_column(
        "payments",
        "gateway_creation_started_at",
    )