from collections.abc import Generator
from sqlite3 import Connection

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import Repository, RepositorySnapshot, SnapshotFile, SourceFile


@pytest.fixture
def database_engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection: Connection, _record: object) -> None:
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


def _repository(name: str) -> Repository:
    return Repository(
        canonical_url=f"https://github.com/acme/{name}",
        owner="acme",
        name=name,
    )


def test_snapshot_commit_is_unique_per_repository(database_engine: Engine) -> None:
    with Session(database_engine) as session:
        repository = _repository("project")
        session.add(repository)
        session.flush()
        session.add_all(
            [
                RepositorySnapshot(repository_id=repository.id, commit_sha="a" * 40),
                RepositorySnapshot(repository_id=repository.id, commit_sha="a" * 40),
            ]
        )

        with pytest.raises(IntegrityError):
            session.commit()


@pytest.mark.parametrize(
    ("source_repository_index", "membership_path"),
    [
        (1, "README.md"),
        (0, "docs/README.md"),
    ],
)
def test_snapshot_file_rejects_cross_repository_or_mismatched_paths(
    database_engine: Engine,
    source_repository_index: int,
    membership_path: str,
) -> None:
    with Session(database_engine) as session:
        repositories = [_repository("first"), _repository("second")]
        session.add_all(repositories)
        session.flush()
        snapshot = RepositorySnapshot(
            repository_id=repositories[0].id,
            commit_sha="b" * 40,
        )
        source_file = SourceFile(
            repository_id=repositories[source_repository_index].id,
            path="README.md",
            content_sha256="c" * 64,
            size_bytes=12,
        )
        session.add_all([snapshot, source_file])
        session.flush()
        session.add(
            SnapshotFile(
                repository_id=repositories[0].id,
                snapshot_id=snapshot.id,
                source_file_id=source_file.id,
                path=membership_path,
            )
        )

        with pytest.raises(IntegrityError):
            session.commit()


def test_snapshot_contains_at_most_one_file_per_path(database_engine: Engine) -> None:
    with Session(database_engine) as session:
        repository = _repository("project")
        session.add(repository)
        session.flush()
        snapshot = RepositorySnapshot(
            repository_id=repository.id,
            commit_sha="d" * 40,
        )
        file_versions = [
            SourceFile(
                repository_id=repository.id,
                path="README.md",
                content_sha256=checksum * 64,
                size_bytes=12,
            )
            for checksum in ("e", "f")
        ]
        session.add_all([snapshot, *file_versions])
        session.flush()
        session.add_all(
            [
                SnapshotFile(
                    repository_id=repository.id,
                    snapshot_id=snapshot.id,
                    source_file_id=file_version.id,
                    path=file_version.path,
                )
                for file_version in file_versions
            ]
        )

        with pytest.raises(IntegrityError):
            session.commit()


def test_source_file_rejects_negative_size(database_engine: Engine) -> None:
    with Session(database_engine) as session:
        repository = _repository("project")
        session.add(repository)
        session.flush()
        session.add(
            SourceFile(
                repository_id=repository.id,
                path="README.md",
                content_sha256="a" * 64,
                size_bytes=-1,
            )
        )

        with pytest.raises(IntegrityError):
            session.commit()
