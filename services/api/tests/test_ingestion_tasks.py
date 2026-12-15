from collections.abc import Generator
from sqlite3 import Connection

import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models import IngestionJob, Repository
from app.workers.tasks import (
    IngestionTaskError,
    process_repository_ingestion_job,
)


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


def _queued_job(engine: Engine) -> IngestionJob:
    with Session(engine) as session:
        repository = Repository(
            canonical_url="https://github.com/acme/project",
            owner="acme",
            name="project",
        )
        session.add(repository)
        session.flush()
        job = IngestionJob(
            repository_id=repository.id,
            idempotency_key="request-1",
        )
        session.add(job)
        session.commit()
        job_id = job.id

    with Session(engine) as session:
        return session.get(IngestionJob, job_id)


def test_duplicate_delivery_does_not_process_claimed_job(database_engine: Engine) -> None:
    job = _queued_job(database_engine)
    processor_calls: list[str] = []

    def processor(claimed_job: IngestionJob) -> dict[str, object]:
        processor_calls.append(str(claimed_job.id))
        return {"resolved_commit_sha": "a" * 40, "files_scanned": 3, "bytes_scanned": 42}

    with Session(database_engine) as session:
        assert process_repository_ingestion_job(session, job.id, processor) == "succeeded"
        assert process_repository_ingestion_job(session, job.id, processor) == "succeeded"

    assert len(processor_calls) == 1
    with Session(database_engine) as session:
        persisted = session.scalar(select(IngestionJob))
        assert persisted.status == "succeeded"
        assert persisted.stage == "succeeded"
        assert persisted.attempt_count == 1
        assert persisted.resolved_commit_sha == "a" * 40
        assert persisted.files_scanned == 3
        assert persisted.bytes_scanned == 42


def test_retryable_failure_moves_job_to_retrying(database_engine: Engine) -> None:
    job = _queued_job(database_engine)

    def processor(_claimed_job: IngestionJob) -> dict[str, object]:
        raise IngestionTaskError(
            "github_temporary_failure",
            "GitHub was temporarily unavailable.",
            retryable=True,
        )

    with Session(database_engine) as session:
        assert process_repository_ingestion_job(session, job.id, processor) == "retrying"

    with Session(database_engine) as session:
        persisted = session.scalar(select(IngestionJob))
        assert persisted.status == "retrying"
        assert persisted.stage == "retrying"
        assert persisted.error_code == "github_temporary_failure"
        assert persisted.finished_at is None
