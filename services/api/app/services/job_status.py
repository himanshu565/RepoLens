from uuid import UUID

from sqlalchemy.orm import Session

from app.models import IngestionJob


def get_job_status(session: Session, job_id: UUID) -> IngestionJob | None:
    return session.get(IngestionJob, job_id)
