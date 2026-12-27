from contextlib import asynccontextmanager

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.database import fetch_jobs, get_setting, initialize_database, set_setting


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Auto Survival Engine API", version="0.2.0",
              description="Local API for the Auto Survival Engine desktop application.",
              lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://tauri.localhost",
        "https://tauri.localhost",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class AutomationState(BaseModel):
    paused: bool


class DashboardSummary(BaseModel):
    channel_connected: bool = False
    total_views: int | None = None
    subscribers: int | None = None
    watch_time_hours: float | None = None
    videos_published: int = 0
    analytics_available: bool = False
    projects_total: int = 0
    jobs_active: int = 0


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "auto-survival-engine", "version": "0.2.0"}


@app.get("/api/dashboard", response_model=DashboardSummary, tags=["dashboard"])
async def dashboard_summary() -> DashboardSummary:
    """Live channel metrics will be added after YouTube OAuth integration."""
    return DashboardSummary()


@app.get("/api/automation", response_model=AutomationState, tags=["automation"])
async def automation_state() -> AutomationState:
    return AutomationState(paused=get_setting("automation_paused", "false") == "true")


@app.post("/api/automation/pause", response_model=AutomationState, tags=["automation"])
async def set_automation_state(state: AutomationState) -> AutomationState:
    set_setting("automation_paused", "true" if state.paused else "false")
    return state


@app.get("/api/jobs", tags=["jobs"])
async def list_jobs(limit: int = Query(default=20, ge=1, le=100)) -> dict:
    items = fetch_jobs(limit=limit)
    return {"items": items, "total": len(items)}
