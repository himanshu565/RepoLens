from uuid import UUID

from sqlalchemy import (
    ForeignKeyConstraint,
    Index,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SnapshotFile(Base):
    __tablename__ = "snapshot_files"
    __table_args__ = (
        ForeignKeyConstraint(
            ["repository_id", "snapshot_id"],
            ["repository_snapshots.repository_id", "repository_snapshots.id"],
            ondelete="CASCADE",
            name="fk_snapshot_files_repository_snapshot",
        ),
        ForeignKeyConstraint(
            ["repository_id", "source_file_id", "path"],
            ["source_files.repository_id", "source_files.id", "source_files.path"],
            name="fk_snapshot_files_repository_source_file_path",
        ),
        PrimaryKeyConstraint("snapshot_id", "source_file_id", name="pk_snapshot_files"),
        UniqueConstraint("snapshot_id", "path", name="uq_snapshot_files_snapshot_path"),
        Index(
            "ix_snapshot_files_repository_snapshot_path",
            "repository_id",
            "snapshot_id",
            "path",
        ),
    )

    repository_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    snapshot_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_file_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    path: Mapped[str] = mapped_column(Text, nullable=False)
