# RepoLens

AI-powered codebase intelligence and developer onboarding platform.

The project is organized as a Nuxt frontend and a FastAPI backend with a separate ingestion worker.

## API foundation

The API currently provides a liveness endpoint at `GET /healthz` and strict GitHub repository URL normalization for the upcoming submission flow. It does not yet persist repositories or enqueue ingestion jobs.

Run the API from `services/api`:

```powershell
python -m pip install -e ".[dev]"
python -m uvicorn app.main:app --reload
python -m pytest
```

## Architecture

- [Architecture overview](./docs/architecture.md)
- [Database design](./docs/database-design.md)
- [Testing strategy and planned test cases](./docs/testing-strategy.md)
- [Practical System Design and AI Engineering](./book.md)
