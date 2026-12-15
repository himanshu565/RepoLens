"""Add immutable repository snapshots and file versions.

Revision ID: 0003_repository_file_snapshots
Revises: 0002_outbox_pending_index
Create Date: 2026-12-13
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_repository_file_snapshots"
down_revision: Union[str, None] = "0002_outbox_pending_index"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "repository_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("repository_id", sa.Uuid(), nullable=False),
        sa.Column("commit_sha", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('building', 'ready', 'failed')",
            name="ck_repository_snapshots_status",
        ),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "repository_id",
            "commit_sha",
            name="uq_repository_snapshots_repository_commit",
        ),
        sa.UniqueConstraint(
            "repository_id",
            "id",
            name="uq_repository_snapshots_repository_id_id",
        ),
    )
    op.create_table(
        "source_files",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("repository_id", sa.Uuid(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.CHAR(length=64), nullable=False),
        sa.Column("git_blob_oid", sa.String(length=64), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("language", sa.String(length=64), nullable=True),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("size_bytes >= 0", name="ck_source_files_size_nonnegative"),
        sa.ForeignKeyConstraint(
            ["repository_id"],
            ["repositories.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "repository_id",
            "path",
            "content_sha256",
            name="uq_source_files_repository_path_sha256",
        ),
        sa.UniqueConstraint(
            "repository_id",
            "id",
            "path",
            name="uq_source_files_repository_id_id_path",
        ),
    )
    op.create_table(
        "snapshot_files",
        sa.Column("repository_id", sa.Uuid(), nullable=False),
        sa.Column("snapshot_id", sa.Uuid(), nullable=False),
        sa.Column("source_file_id", sa.Uuid(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(
            ["repository_id", "snapshot_id"],
            ["repository_snapshots.repository_id", "repository_snapshots.id"],
            ondelete="CASCADE",
            name="fk_snapshot_files_repository_snapshot",
        ),
        sa.ForeignKeyConstraint(
            ["repository_id", "source_file_id", "path"],
            ["source_files.repository_id", "source_files.id", "source_files.path"],
            name="fk_snapshot_files_repository_source_file_path",
        ),
        sa.PrimaryKeyConstraint("snapshot_id", "source_file_id", name="pk_snapshot_files"),
        sa.UniqueConstraint("snapshot_id", "path", name="uq_snapshot_files_snapshot_path"),
    )
    op.create_index(
        "ix_snapshot_files_repository_snapshot_path",
        "snapshot_files",
        ["repository_id", "snapshot_id", "path"],
    )


def downgrade() -> None:
    op.drop_index("ix_snapshot_files_repository_snapshot_path", table_name="snapshot_files")
    op.drop_table("snapshot_files")
    op.drop_table("source_files")
    op.drop_table("repository_snapshots")
