import logging
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.routes.jobs import router as jobs_router
from app.api.v1.routes.repositories import router as repositories_router
from app.db.session import DatabaseConfigurationError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    dispatcher_enabled = os.getenv("REPOLENS_OUTBOX_DISPATCHER_ENABLED", "false").lower() == "true"
    dispatcher_thread: Thread | None = None
    stop_event = Event()

    if dispatcher_enabled:
        if not os.getenv("DATABASE_URL") or not os.getenv("CELERY_BROKER_URL"):
            raise RuntimeError(
                "DATABASE_URL and CELERY_BROKER_URL are required when the outbox dispatcher is enabled."
            )
        from app.workers.outbox_dispatcher import run_outbox_dispatcher

        dispatcher_thread = Thread(
            target=run_outbox_dispatcher,
            args=(stop_event,),
            name="repolens-outbox-dispatcher",
            daemon=True,
        )
        dispatcher_thread.start()

    try:
        yield
    finally:
        if dispatcher_thread is not None:
            stop_event.set()
            dispatcher_thread.join(timeout=10)
            if dispatcher_thread.is_alive():
                logger.warning("Outbox dispatcher did not stop before the shutdown timeout.")


app = FastAPI(title="RepoLens API", version="0.1.0", lifespan=lifespan)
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
