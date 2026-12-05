"""add product catalog fields

Revision ID: 2e0c3c72f0c3
Revises: b3674b93e576
Create Date: 2026-12-05 17:39:24.018472

"""
from typing import Sequence, Union
from sqlalchemy.dialects import postgresql
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '2e0c3c72f0c3'
down_revision: Union[str, Sequence[str], None] = 'b3674b93e576'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column("products", sa.Column("brand", sa.String(length=100), nullable=True))
    op.add_column("products", sa.Column("subcategory", sa.String(length=100), nullable=True))
    op.add_column("products", sa.Column("image_url", sa.Text(), nullable=True))
    op.add_column("products", sa.Column("mrp", sa.Numeric(10, 2), nullable=True))
    op.add_column("products", sa.Column("rating", sa.Numeric(2, 1), nullable=True))
    op.add_column("products", sa.Column("rating_count", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("products", sa.Column("warranty_months", sa.Integer(), nullable=True))
    op.add_column(
        "products",
        sa.Column("specs", postgresql.JSONB(astext_type=sa.Text()), nullable=False,
                  server_default=sa.text("'{}'::jsonb")),
    )
    op.add_column(
        "products",
        sa.Column("highlights", postgresql.JSONB(astext_type=sa.Text()), nullable=False,
                  server_default=sa.text("'[]'::jsonb")),
    )
    op.create_index("ix_products_brand", "products", ["brand"])


def downgrade() -> None:
    op.drop_index("ix_products_brand", table_name="products")
    for column in ("highlights", "specs", "warranty_months", "rating_count", "rating",
                   "mrp", "image_url", "subcategory", "brand"):
        op.drop_column("products", column)