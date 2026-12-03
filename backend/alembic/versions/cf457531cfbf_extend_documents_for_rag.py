"""extend documents for rag

Revision ID: cf457531cfbf
Revises: 3630ba09f5c1
Create Date: 2026-12-03 15:32:46.824899

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'cf457531cfbf'
down_revision: Union[str, Sequence[str], None] = '3630ba09f5c1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.execute("DELETE FROM documents WHERE embedding IS NULL")

    op.add_column("documents", sa.Column("doc_id", sa.String(length=36), nullable=False, server_default="legacy"))
    op.alter_column("documents", "doc_id", server_default=None)
    op.add_column("documents", sa.Column("filename", sa.String(length=255), nullable=True))
    op.add_column("documents", sa.Column("page_number", sa.Integer(), nullable=True))
    op.add_column("documents", sa.Column("chunk_index", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("documents", sa.Column("file_hash", sa.String(length=64), nullable=True))
    op.add_column("documents", sa.Column("embedding_model", sa.String(length=100), nullable=True))
    op.add_column("documents", sa.Column("uploaded_by", sa.Integer(), nullable=True))

    op.create_foreign_key(
        "fk_documents_uploaded_by_users",
        "documents",
        "users",
        ["uploaded_by"],
        ["id"],
        ondelete="SET NULL"
    )

    op.create_index("ix_documents_doc_id", "documents", ["doc_id"])
    op.create_index("ix_documents_file_hash", "documents", ["file_hash"])

    op.create_unique_constraint(
        "uq_documents_doc_chunk",
        "documents",
        ["doc_id", "chunk_index"]
    )

    op.execute(
        "ALTER TABLE documents ALTER COLUMN embedding TYPE vector(384) USING NULL::vector(384)"
    )

    op.execute(
        "CREATE INDEX ix_documents_embedding_hnsw ON documents USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_documents_embedding_hnsw")

    op.execute(
        "ALTER TABLE documents ALTER COLUMN embedding TYPE vector(1536) USING NULL::vector(1536)"
    )

    op.drop_constraint("uq_documents_doc_chunk", "documents", type_="unique")
    op.drop_index("ix_documents_file_hash", table_name="documents")
    op.drop_index("ix_documents_doc_id", table_name="documents")

    op.drop_constraint(
        "fk_documents_uploaded_by_users",
        "documents",
        type_="foreignkey"
    )

    for column in (
        "uploaded_by",
        "embedding_model",
        "file_hash",
        "chunk_index",
        "page_number",
        "filename",
        "doc_id"
    ):
        op.drop_column("documents", column)