from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.database import (
    cancel_job, create_job, create_project, fetch_jobs, fetch_projects, get_setting,
    initialize_database, retry_job, set_setting, update_job_status,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Auto Survival Engine API", version="0.4.0",
              description="Local API for the Auto Survival Engine desktop application.",
              lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173", "http://localhost:5173",
        "http://tauri.localhost", "https://tauri.localhost",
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


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    format: Literal["short", "long", "series"]


class JobCreate(BaseModel):
    kind: Literal["research", "script", "images", "voiceover", "video", "publish"]
    title: str = Field(min_length=1, max_length=160)


class JobStatusUpdate(BaseModel):
    status: Literal["queued", "running", "paused", "completed", "failed", "cancelled"]
    progress: int | None = Field(default=None, ge=0, le=100)
    error_message: str | None = Field(default=None, max_length=2000)


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "auto-survival-engine", "version": "0.4.0"}


@app.get("/api/dashboard", response_model=DashboardSummary, tags=["dashboard"])
async def dashboard_summary() -> DashboardSummary:
    projects = fetch_projects(limit=500)
    jobs = fetch_jobs(limit=100)
    active = sum(1 for job in jobs if job["status"] in {"queued", "running", "paused"})
    return DashboardSummary(projects_total=len(projects), jobs_active=active)


@app.get("/api/automation", response_model=AutomationState, tags=["automation"])
async def automation_state() -> AutomationState:
    return AutomationState(paused=get_setting("automation_paused", "false") == "true")


@app.post("/api/automation/pause", response_model=AutomationState, tags=["automation"])
async def set_automation_state(state: AutomationState) -> AutomationState:
    set_setting("automation_paused", "true" if state.paused else "false")
    return state


@app.get("/api/projects", tags=["projects"])
async def list_projects(limit: int = Query(default=50, ge=1, le=200)) -> dict:
    items = fetch_projects(limit=limit)
    return {"items": items, "total": len(items)}


@app.post("/api/projects", status_code=201, tags=["projects"])
async def add_project(project: ProjectCreate) -> dict:
    return create_project(project.title, project.format)


@app.get("/api/jobs", tags=["jobs"])
async def list_jobs(limit: int = Query(default=20, ge=1, le=100)) -> dict:
    items = fetch_jobs(limit=limit)
    return {"items": items, "total": len(items)}


@app.post("/api/jobs", status_code=201, tags=["jobs"])
async def add_job(job: JobCreate) -> dict:
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused; resume it before queueing work.")
    return create_job(job.kind, job.title)


@app.post("/api/jobs/{job_id}/status", tags=["jobs"])
async def change_job_status(job_id: str, update: JobStatusUpdate) -> dict:
    job = update_job_status(job_id, update.status, update.progress, update.error_message)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.post("/api/jobs/{job_id}/cancel", tags=["jobs"])
async def stop_job(job_id: str) -> dict:
    job = cancel_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job["status"] != "cancelled":
        raise HTTPException(status_code=409, detail="This job is already in a terminal state.")
    return job


@app.post("/api/jobs/{job_id}/retry", tags=["jobs"])
async def requeue_job(job_id: str) -> dict:
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = retry_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found.")
    if job["status"] != "queued":
        raise HTTPException(status_code=409, detail="Only failed or cancelled jobs can be retried.")
    return job
