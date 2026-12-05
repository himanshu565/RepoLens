from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.ingestion.github_url import GitHubUrlError, canonicalize_github_url
from app.schemas.repository import RepositorySubmissionRequest, RepositorySubmissionResponse
from app.services.repository_submission import (
    ActiveIngestionConflict,
    IdempotencyConflict,
    submit_repository,
)

router = APIRouter(tags=["repositories"])


@router.post(
    "/repositories",
    response_model=RepositorySubmissionResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def create_repository(
    request: RepositorySubmissionRequest,
    idempotency_key: str = Header(alias="Idempotency-Key", min_length=1, max_length=255),
    session: Session = Depends(get_session),
) -> RepositorySubmissionResponse:
    if idempotency_key != idempotency_key.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "invalid_idempotency_key", "message": "The idempotency key is invalid."},
        )

    try:
        canonical_url = canonicalize_github_url(request.github_url)
    except GitHubUrlError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_github_url", "message": str(exc)},
        ) from exc

    try:
        result = submit_repository(session, canonical_url, idempotency_key)
    except IdempotencyConflict as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "idempotency_key_conflict",
                "message": "This idempotency key was already used for a different repository.",
            },
        ) from exc
    except ActiveIngestionConflict as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "code": "ingestion_already_active",
                "message": "An ingestion for this repository is already active.",
            },
        ) from exc

    return RepositorySubmissionResponse(
        repository_id=result.repository_id,
        job_id=result.job_id,
        status=result.status,
    )
