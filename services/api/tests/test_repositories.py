from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_engine, get_session
from app.main import app
from app.models import IngestionJob, OutboxEvent, Repository


@pytest.fixture
def database_engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def client(database_engine: Engine) -> Generator[TestClient, None, None]:
    def override_session() -> Generator[Session, None, None]:
        with Session(database_engine) as session:
            yield session

    app.dependency_overrides[get_session] = override_session
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()


def test_submission_persists_repository_job_and_outbox_event(
    client: TestClient,
    database_engine: Engine,
) -> None:
    response = client.post(
        "/api/v1/repositories",
        headers={"Idempotency-Key": "request-1"},
        json={"github_url": "https://github.com/ExampleOrg/RepoLens"},
    )

    assert response.status_code == 202
    result = response.json()
    assert result["status"] == "queued"

    with Session(database_engine) as session:
        repository = session.scalar(select(Repository))
        job = session.scalar(select(IngestionJob))
        event = session.scalar(select(OutboxEvent))
        assert repository.canonical_url == "https://github.com/exampleorg/repolens"
        assert result["repository_id"] == str(repository.id)
        assert result["job_id"] == str(job.id)
        assert event.payload == {"job_id": str(job.id)}


def test_repeated_idempotency_key_returns_original_job(
    client: TestClient,
    database_engine: Engine,
) -> None:
    payload = {"github_url": "https://github.com/example/repo"}
    headers = {"Idempotency-Key": "request-1"}
    first = client.post("/api/v1/repositories", headers=headers, json=payload)
    second = client.post("/api/v1/repositories", headers=headers, json=payload)

    assert first.status_code == second.status_code == 202
    assert first.json() == second.json()
    with Session(database_engine) as session:
        assert session.scalar(select(func.count()).select_from(IngestionJob)) == 1
        assert session.scalar(select(func.count()).select_from(OutboxEvent)) == 1


def test_idempotency_key_cannot_be_reused_for_another_repository(client: TestClient) -> None:
    headers = {"Idempotency-Key": "request-1"}
    client.post(
        "/api/v1/repositories",
        headers=headers,
        json={"github_url": "https://github.com/example/repo"},
    )
    response = client.post(
        "/api/v1/repositories",
        headers=headers,
        json={"github_url": "https://github.com/example/other"},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "idempotency_key_conflict"


def test_second_active_job_for_repository_is_rejected(client: TestClient) -> None:
    client.post(
        "/api/v1/repositories",
        headers={"Idempotency-Key": "request-1"},
        json={"github_url": "https://github.com/example/repo"},
    )
    response = client.post(
        "/api/v1/repositories",
        headers={"Idempotency-Key": "request-2"},
        json={"github_url": "https://github.com/example/repo"},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "ingestion_already_active"


def test_invalid_github_url_is_rejected_before_persistence(
    client: TestClient,
    database_engine: Engine,
) -> None:
    response = client.post(
        "/api/v1/repositories",
        headers={"Idempotency-Key": "request-1"},
        json={"github_url": "https://github.com.evil.example/owner/repo"},
    )

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_github_url"
    with Session(database_engine) as session:
        assert session.scalar(select(func.count()).select_from(Repository)) == 0


def test_idempotency_key_is_required(client: TestClient) -> None:
    response = client.post(
        "/api/v1/repositories",
        json={"github_url": "https://github.com/example/repo"},
    )

    assert response.status_code == 422


def test_submission_rejects_unexpected_request_fields(client: TestClient) -> None:
    response = client.post(
        "/api/v1/repositories",
        headers={"Idempotency-Key": "request-1"},
        json={"github_url": "https://github.com/example/repo", "branch": "main"},
    )

    assert response.status_code == 422


def test_job_status_returns_persisted_progress(client: TestClient) -> None:
    submission = client.post(
        "/api/v1/repositories",
        headers={"Idempotency-Key": "request-1"},
        json={"github_url": "https://github.com/example/repo"},
    )
    job_id = submission.json()["job_id"]

    response = client.get(f"/api/v1/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json() == {
        "job_id": job_id,
        "repository_id": submission.json()["repository_id"],
        "status": "queued",
        "stage": None,
        "attempt_count": 0,
        "files_scanned": 0,
        "bytes_scanned": 0,
        "error_code": None,
        "error_message": None,
    }


def test_job_status_returns_not_found_for_unknown_job(client: TestClient) -> None:
    response = client.get("/api/v1/jobs/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "job_not_found"


def test_submission_without_database_configuration_returns_service_unavailable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    app.dependency_overrides.clear()
    get_engine.cache_clear()
    try:
        with TestClient(app) as test_client:
            response = test_client.post(
                "/api/v1/repositories",
                headers={"Idempotency-Key": "request-1"},
                json={"github_url": "https://github.com/example/repo"},
            )
    finally:
        get_engine.cache_clear()

    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "database_not_configured"
