import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.models import IngestionJob
from app.models.repository import utc_now
from app.workers.celery_app import INGESTION_TASK_NAME, celery_app

logger = logging.getLogger(__name__)


class IngestionTaskError(RuntimeError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def claim_ingestion_job(session: Session, job_id: UUID) -> IngestionJob | None:
    now = utc_now()
    result = session.execute(
        update(IngestionJob)
        .where(
            IngestionJob.id == job_id,
            IngestionJob.status.in_(("queued", "retrying")),
        )
        .values(
            status="running",
            stage="claimed",
            attempt_count=IngestionJob.attempt_count + 1,
            started_at=IngestionJob.started_at,
            updated_at=now,
        )
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        session.rollback()
        return None

    job = session.scalar(select(IngestionJob).where(IngestionJob.id == job_id))
    if job is None:
        session.rollback()
        return None

    if job.started_at is None:
        job.started_at = now
    session.commit()
    return job


def mark_ingestion_succeeded(
    session: Session,
    job: IngestionJob,
    *,
    resolved_commit_sha: str | None = None,
    stage: str = "succeeded",
    files_scanned: int | None = None,
    bytes_scanned: int | None = None,
) -> None:
    job.status = "succeeded"
    job.stage = stage
    job.finished_at = utc_now()
    job.updated_at = utc_now()
    job.error_code = None
    job.error_message = None
    if resolved_commit_sha is not None:
        job.resolved_commit_sha = resolved_commit_sha
    if files_scanned is not None:
        job.files_scanned = files_scanned
    if bytes_scanned is not None:
        job.bytes_scanned = bytes_scanned
    session.commit()


def mark_ingestion_failed(
    session: Session,
    job: IngestionJob,
    error: IngestionTaskError,
) -> None:
    status = "retrying" if error.retryable and job.attempt_count < job.max_attempts else "failed"
    job.status = status
    job.stage = "failed" if status == "failed" else "retrying"
    job.error_code = error.code
    job.error_message = error.message[:512]
    job.updated_at = utc_now()
    if status == "failed":
        job.finished_at = utc_now()
    session.commit()


def process_repository_ingestion_job(
    session: Session,
    job_id: str | UUID,
    processor: Callable[[IngestionJob], dict[str, Any]] | None = None,
) -> str:
    try:
        normalized_job_id = UUID(str(job_id))
    except (TypeError, ValueError):
        logger.warning("Ignoring ingestion task with invalid job ID %r.", job_id)
        return "ignored"

    job = claim_ingestion_job(session, normalized_job_id)
    if job is None:
        session.rollback()
        existing = session.scalar(select(IngestionJob).where(IngestionJob.id == normalized_job_id))
        return existing.status if existing is not None else "missing"

    if processor is None:
        mark_ingestion_failed(
            session,
            job,
            IngestionTaskError(
                "ingestion_processor_not_implemented",
                "Repository ingestion processing is not implemented.",
                retryable=False,
            ),
        )
        return "failed"

    try:
        result = processor(job)
        mark_ingestion_succeeded(
            session,
            job,
            resolved_commit_sha=result.get("resolved_commit_sha"),
            stage=result.get("stage", "succeeded"),
            files_scanned=result.get("files_scanned"),
            bytes_scanned=result.get("bytes_scanned"),
        )
        return "succeeded"
    except IngestionTaskError as exc:
        mark_ingestion_failed(session, job, exc)
        return job.status
    except Exception:
        logger.exception("Unexpected failure while processing ingestion job %s.", job.id)
        mark_ingestion_failed(
            session,
            job,
            IngestionTaskError(
                "ingestion_unexpected_error",
                "Repository ingestion failed unexpectedly.",
                retryable=True,
            ),
        )
        return job.status


@celery_app.task(name=INGESTION_TASK_NAME)
def process_repository_ingestion(job_id: str) -> str:
    with Session(get_engine()) as session:
        return process_repository_ingestion_job(session, job_id)
