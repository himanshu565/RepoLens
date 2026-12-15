# RepoLens

AI-powered codebase intelligence and developer onboarding platform.

The project is organized as a Next.js frontend and a FastAPI backend with a separate ingestion worker.

## Web app

Run these commands from the repository root:

```powershell
npm install
npm run dev
npm test
```

Use `npm run build` to create a production build and `npm start` to serve it.

## API foundation

The API provides `GET /healthz`, `POST /api/v1/repositories`, and `GET /api/v1/jobs/{job_id}`. Submission validates and canonicalizes a public GitHub URL, then transactionally stores the repository, an idempotent queued job, and an outbox event. When enabled, the API dispatches outbox events to Redis; the Celery ingestion task and repository processing are the next step.

Run the API from `services/api`:

```powershell
python -m pip install -e ".[dev]"
$env:POSTGRES_USER = "repolens"
$env:POSTGRES_DB = "repolens"
$env:POSTGRES_PASSWORD = "local-development-password"
docker compose -f ..\..\infrastructure\docker-compose.yml up -d
$env:DATABASE_URL = "postgresql+psycopg://repolens:local-development-password@localhost:5432/repolens"
$env:CELERY_BROKER_URL = "redis://localhost:6379/0"
$env:REPOLENS_OUTBOX_DISPATCHER_ENABLED = "true"
$env:REPOLENS_WEB_ORIGINS = "http://localhost:3000"
python -m alembic -c alembic.ini upgrade head
python -m uvicorn app.main:app --reload
python -m pytest
```

The Compose file starts PostgreSQL and Redis bound to localhost. Replace the sample local password before starting; never reuse it outside local development or commit real credentials. `DATABASE_URL` is required for repository storage. Set `REPOLENS_OUTBOX_DISPATCHER_ENABLED` to `true` only when both `DATABASE_URL` and `CELERY_BROKER_URL` are configured. The Celery task now claims jobs with guarded state transitions and suppresses duplicate delivery; repository processing will be added on the next ingestion stage. Set `REPOLENS_WEB_ORIGINS` to a comma-separated list of allowed frontend origins when they differ from the local default. The web app's API base defaults to `http://localhost:8000` and can be overridden at runtime with `REPOLENS_API_BASE`.

See [backend learnings](./docs/learn.md) for design notes and trade-offs.

## Architecture

- [Architecture overview](./docs/architecture.md)
- [Database design](./docs/database-design.md)
- [Testing strategy and planned test cases](./docs/testing-strategy.md)
- [Practical System Design and AI Engineering](./book.md)
