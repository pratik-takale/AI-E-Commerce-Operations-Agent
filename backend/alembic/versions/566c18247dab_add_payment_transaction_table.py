"""add payment transaction table

Revision ID: 566c18247dab
Revises: 4108bbb6fef1
Create Date: 2026-12-09 19:55:13.339954

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Revision identifiers
revision: str = "566c18247dab"
down_revision: Union[str, Sequence[str], None] = "4108bbb6fef1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create payment transaction table."""

    op.create_table(
        "payments",

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "order_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "payment_method",
            sa.String(length=20),
            nullable=False,
        ),

        sa.Column(
            "payment_status",
            sa.String(length=30),
            nullable=False,
        ),

        sa.Column(
            "amount",
            sa.Numeric(precision=10, scale=2),
            nullable=False,
        ),

        sa.Column(
            "currency",
            sa.String(length=3),
            nullable=False,
        ),

        sa.Column(
            "razorpay_order_id",
            sa.String(length=100),
            nullable=True,
        ),

        sa.Column(
            "razorpay_payment_id",
            sa.String(length=100),
            nullable=True,
        ),

        sa.Column(
            "razorpay_refund_id",
            sa.String(length=100),
            nullable=True,
        ),

        sa.Column(
            "idempotency_key",
            sa.String(length=100),
            nullable=False,
        ),

        sa.Column(
            "failure_reason",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "paid_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "refunded_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),

        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),

        sa.CheckConstraint(
            "payment_method IN ('cod', 'razorpay')",
            name="ck_payments_method",
        ),

        sa.CheckConstraint(
            "payment_status IN "
            "('pending', 'authorized', 'paid', 'failed', "
            "'cancelled', 'refund_pending', 'refunded')",
            name="ck_payments_status",
        ),

        sa.CheckConstraint(
            "amount >= 0",
            name="ck_payments_amount_nonneg",
        ),

        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
        ),

        sa.PrimaryKeyConstraint("id"),

        sa.UniqueConstraint("idempotency_key"),
        sa.UniqueConstraint("razorpay_order_id"),
        sa.UniqueConstraint("razorpay_payment_id"),
        sa.UniqueConstraint("razorpay_refund_id"),
    )

    op.create_index(
        op.f("ix_payments_order_id"),
        "payments",
        ["order_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_payments_payment_status"),
        "payments",
        ["payment_status"],
        unique=False,
    )


def downgrade() -> None:
    """Remove payment transaction table."""

    op.drop_index(
        op.f("ix_payments_payment_status"),
        table_name="payments",
    )

    op.drop_index(
        op.f("ix_payments_order_id"),
        table_name="payments",
    )

    op.drop_table("payments")