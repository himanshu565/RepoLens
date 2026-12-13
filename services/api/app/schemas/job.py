from uuid import UUID

from pydantic import BaseModel


class JobStatusResponse(BaseModel):
    job_id: UUID
    repository_id: UUID
    status: str
    stage: str | None
    attempt_count: int
    files_scanned: int
    bytes_scanned: int
    error_code: str | None
    error_message: str | None
