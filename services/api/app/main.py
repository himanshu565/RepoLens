import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.routes.jobs import router as jobs_router
from app.api.v1.routes.repositories import router as repositories_router
from app.db.session import DatabaseConfigurationError

app = FastAPI(title="RepoLens API", version="0.1.0")
web_origins = [
    origin.strip()
    for origin in os.getenv("REPOLENS_WEB_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=web_origins,
    allow_methods=["POST"],
    allow_headers=["Content-Type", "Idempotency-Key"],
)
app.include_router(repositories_router, prefix="/api/v1")
app.include_router(jobs_router, prefix="/api/v1")


@app.exception_handler(DatabaseConfigurationError)
async def database_configuration_error(
    _request: Request,
    exc: DatabaseConfigurationError,
) -> JSONResponse:
    return JSONResponse(
        status_code=503,
        content={
            "detail": {
                "code": "database_not_configured",
                "message": str(exc),
            }
        },
    )


@app.get("/healthz", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
