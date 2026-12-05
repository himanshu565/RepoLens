from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import IngestionJob, OutboxEvent, Repository


class IdempotencyConflict(Exception):
    pass


class ActiveIngestionConflict(Exception):
    pass


@dataclass(frozen=True)
class SubmissionResult:
    repository_id: UUID
    job_id: UUID
    status: str


def submit_repository(session: Session, canonical_url: str, idempotency_key: str) -> SubmissionResult:
    existing_job = _find_job_by_idempotency_key(session, idempotency_key)
    if existing_job:
        return _result_for_existing_job(existing_job, canonical_url)

    owner, name = canonical_url.removeprefix("https://github.com/").split("/", maxsplit=1)
    try:
        repository = session.scalar(select(Repository).where(Repository.canonical_url == canonical_url))
        if repository is None:
            repository = Repository(canonical_url=canonical_url, owner=owner, name=name)
            session.add(repository)
            session.flush()

        active_job = session.scalar(
            select(IngestionJob).where(
                IngestionJob.repository_id == repository.id,
                IngestionJob.status.in_(("queued", "running", "retrying")),
            )
        )
        if active_job:
            raise ActiveIngestionConflict

        job = IngestionJob(repository_id=repository.id, idempotency_key=idempotency_key)
        session.add(job)
        session.flush()
        session.add(
            OutboxEvent(
                ingestion_job_id=job.id,
                event_type="repository.ingest.requested",
                payload={"job_id": str(job.id)},
            )
        )

        session.commit()
    except IntegrityError:
        session.rollback()
        existing_job = _find_job_by_idempotency_key(session, idempotency_key)
        if existing_job:
            return _result_for_existing_job(existing_job, canonical_url)

        repository = session.scalar(select(Repository).where(Repository.canonical_url == canonical_url))
        if repository:
            active_job = session.scalar(
                select(IngestionJob).where(
                    IngestionJob.repository_id == repository.id,
                    IngestionJob.status.in_(("queued", "running", "retrying")),
                )
            )
            if active_job:
                raise ActiveIngestionConflict from None
        raise

    return SubmissionResult(repository_id=repository.id, job_id=job.id, status=job.status)


def _find_job_by_idempotency_key(session: Session, idempotency_key: str) -> IngestionJob | None:
    return session.scalar(
        select(IngestionJob).where(IngestionJob.idempotency_key == idempotency_key)
    )


def _result_for_existing_job(job: IngestionJob, canonical_url: str) -> SubmissionResult:
    if job.repository.canonical_url != canonical_url:
        raise IdempotencyConflict
    return SubmissionResult(repository_id=job.repository_id, job_id=job.id, status=job.status)
