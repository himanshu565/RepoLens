from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.schemas.job import JobStatusResponse
from app.services.job_status import get_job_status

router = APIRouter(tags=["jobs"])


@router.get("/jobs/{job_id}", response_model=JobStatusResponse)
def read_job_status(
    job_id: UUID,
    session: Session = Depends(get_session),
) -> JobStatusResponse:
    job = get_job_status(session, job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "job_not_found", "message": "The ingestion job was not found."},
        )

    return JobStatusResponse(
        job_id=job.id,
        repository_id=job.repository_id,
        status=job.status,
        stage=job.stage,
        attempt_count=job.attempt_count,
        files_scanned=job.files_scanned,
        bytes_scanned=job.bytes_scanned,
        error_code=job.error_code,
        error_message=job.error_message,
    )
