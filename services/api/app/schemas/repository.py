from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from app.ingestion.github_url import GitHubUrlError, canonicalize_github_url


class RepositorySubmissionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    github_url: str


class RepositorySubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    github_url: str

    @field_validator("github_url")
    @classmethod
    def normalize_github_url(cls, value: str) -> str:
        try:
            return canonicalize_github_url(value)
        except GitHubUrlError as exc:
            raise ValueError(str(exc)) from exc


class RepositorySubmissionResponse(BaseModel):
    repository_id: UUID
    job_id: UUID
    status: str
