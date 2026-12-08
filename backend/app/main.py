from fastapi import FastAPI

app = FastAPI(
    title="str-ops-bridge",
    version="0.1.0",
    description="Open-source sidecar reconciliation layer for STR platforms",
)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    """Return service health status."""
    return {"status": "ok"}
