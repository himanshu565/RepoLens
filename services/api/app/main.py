from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.api.v1.routes.repositories import router as repositories_router
from app.db.session import DatabaseConfigurationError

app = FastAPI(title="RepoLens API", version="0.1.0")
app.include_router(repositories_router, prefix="/api/v1")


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
