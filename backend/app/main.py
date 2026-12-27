from fastapi import FastAPI

app = FastAPI(
    title="Auto Survival Engine API",
    version="0.1.0",
    description="Local API for the Auto Survival Engine desktop application.",
)


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str]:
    """Return a lightweight health status for the desktop shell."""
    return {"status": "ok", "service": "auto-survival-engine"}
