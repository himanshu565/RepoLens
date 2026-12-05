# RepoLens

AI-powered codebase intelligence and developer onboarding platform.

The project is organized as a Nuxt frontend and a FastAPI backend with a separate ingestion worker.

## Web app

Run these commands from the repository root:

```powershell
npm install
npm run dev
npm test
```

Use `npm run build` to create a production build.

## API foundation

The API provides `GET /healthz` and `POST /api/v1/repositories`. Submission validates and canonicalizes a public GitHub URL, then transactionally stores the repository, an idempotent queued job, and an outbox event. Queue publishing and ingestion are not implemented yet.

Run the API from `services/api`:

```powershell
python -m pip install -e ".[dev]"
$env:DATABASE_URL = "postgresql+psycopg://user:password@localhost:5432/repolens"
python -m alembic -c alembic.ini upgrade head
python -m uvicorn app.main:app --reload
python -m pytest
```

`DATABASE_URL` is required for repository submission. Keep credentials in environment variables; do not commit them.

## Architecture

- [Architecture overview](./docs/architecture.md)
- [Database design](./docs/database-design.md)
- [Testing strategy and planned test cases](./docs/testing-strategy.md)
- [Practical System Design and AI Engineering](./book.md)
