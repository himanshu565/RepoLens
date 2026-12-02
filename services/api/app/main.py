from fastapi import FastAPI

app = FastAPI(title="RepoLens API", version="0.1.0")


@app.get("/healthz", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
