from contextlib import asynccontextmanager
from typing import Literal
from pathlib import Path
import re
import json

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.worker import JobWorker
from app.providers import llm_is_configured
from app.story_generation import generate_story_batch
from app.voiceover import generate_voiceover_batch
from app.sound_effects import generate_sound_effects_batch
from app.scene_planner import build_scene_plan
from app.image_generation import generate_images_batch, image_is_configured
from app.video_rendering import render_video_batch
from app.editorial import generate_batch_short_script, generate_long_script, read_editorial_script
from app.editorial_voiceover import generate_editorial_voiceover, editorial_voiceover_status
from app.editorial_video import render_editorial_video
from app import youtube_integration
from app.competitor_research import research_competitors
from app.analytics_learning import performance_report, build_learning_brief
from app import publishing, media_library
from app.niche_intelligence import discover_niches, deep_dive_niche, research_subniche
from app.trend_sources import collect_independent_trends
from app.market_outlook import build_market_outlook
from app.decision_brief import build_decision_brief
from app.pilot_blueprint import build_pilot_blueprint
from app.content_quality import audit_editorial_package
from app.pilot_script import generate_pilot_script, read_pilot_script
from app.pilot_production import (PilotProductionError, approve_pilot_script, generate_pilot_production, read_pilot_production)

from app.database import (
    cancel_job, create_job, create_project, fetch_jobs, fetch_projects, get_setting,
    fetch_story_bible, fetch_story_days, initialize_database, retry_job, save_story_bible,
    save_story_day, set_setting, update_job_status, save_scene_plan, fetch_scene_plans,
    fetch_research_runs, fetch_niche_scans, save_trend_scan, fetch_trend_scans,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    initialize_database()
    publishing.initialize_publishing()
    await worker.start()
    try:
        yield
    finally:
        await worker.stop()


worker = JobWorker(handlers={**({"script": generate_story_batch} if llm_is_configured() else {}), **({"images": generate_images_batch} if image_is_configured() else {}), "voiceover": generate_voiceover_batch, "sound_effects": generate_sound_effects_batch, "video": render_video_batch, "short_script": generate_batch_short_script, "long_script": generate_long_script, "editorial_voiceover": generate_editorial_voiceover, "editorial_video": render_editorial_video, **({"pilot_script": generate_pilot_script} if llm_is_configured() else {}), "pilot_production": generate_pilot_production})

app = FastAPI(title="Auto Survival Engine API", version="0.5.0",
              description="Local API for the Auto Survival Engine desktop application.",
              lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173", "http://localhost:5173",
        "http://tauri.localhost", "https://tauri.localhost",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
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
    kind: Literal["research", "script", "short_script", "long_script", "images", "voiceover", "sound_effects", "video", "editorial_voiceover", "editorial_video", "pilot_script", "publish"]
    title: str = Field(min_length=1, max_length=160)


class JobStatusUpdate(BaseModel):
    status: Literal["queued", "running", "paused", "completed", "failed", "cancelled"]
    progress: int | None = Field(default=None, ge=0, le=100)
    error_message: str | None = Field(default=None, max_length=2000)


class StoryBibleUpdate(BaseModel):
    setting: str = Field(default="", max_length=12000)
    protagonist: str = Field(default="", max_length=12000)
    survival_rules: str = Field(default="", max_length=12000)
    tone_and_style: str = Field(default="", max_length=12000)
    continuity_notes: str = Field(default="", max_length=20000)


class SoundEffectsRequest(BaseModel):
    voice_gain: float = Field(default=1.0, ge=0.5, le=1.25)
    effects_gain: float = Field(default=0.18, ge=0.02, le=0.35)


class CompetitorResearchRequest(BaseModel):
    queries: list[str] = Field(min_length=1, max_length=3)
    max_results: int = Field(default=20, ge=5, le=25)


class EditorialAuditRequest(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    narration: str = Field(min_length=1, max_length=30000)
    content_format: Literal["short", "long"] = "long"
    sources: list[dict] = Field(default_factory=list, max_length=30)
    claims: list[dict] = Field(default_factory=list, max_length=60)


class PublishingDraftCreate(BaseModel):
    project_id: str = Field(min_length=1, max_length=80)
    content_type: Literal["short", "long"]
    batch_number: int | None = Field(default=None, ge=1, le=10)
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=5000)


class PublishingDraftStatus(BaseModel):
    status: Literal["approved_for_manual_upload", "rejected"]


class PublishingScheduleUpdate(BaseModel):
    scheduled_at: str = Field(min_length=20, max_length=40)
    timezone: str = Field(min_length=1, max_length=80)


class StoryDayUpdate(BaseModel):
    title: str = Field(default="", max_length=300)
    narration: str = Field(default="", max_length=30000)
    visual_prompts: list[str] = Field(default_factory=list, max_length=40)
    status: Literal["draft", "review", "approved"] = "draft"


@app.get("/api/worker", tags=["system"])
async def worker_status() -> dict:
    return {
        **worker.status(),
        "story_generation_configured": "script" in worker.handlers,
        "voiceover_configured": "voiceover" in worker.handlers,
        "sound_effects_configured": "sound_effects" in worker.handlers,
        "image_generation_configured": "images" in worker.handlers,
        "editorial_configured": "short_script" in worker.handlers and "long_script" in worker.handlers,
        "editorial_voiceover_configured": "editorial_voiceover" in worker.handlers,
        "editorial_video_configured": "editorial_video" in worker.handlers,
    }


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "auto-survival-engine", "version": "0.5.0"}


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


@app.get("/api/projects/{project_id}/story-bible", tags=["story"])
async def get_project_story_bible(project_id: str) -> dict:
    bible = fetch_story_bible(project_id)
    if bible is None:
        raise HTTPException(status_code=404, detail="Story bible not found for this project.")
    return bible


@app.put("/api/projects/{project_id}/story-bible", tags=["story"])
async def put_project_story_bible(project_id: str, bible: StoryBibleUpdate) -> dict:
    saved = save_story_bible(project_id, bible.model_dump())
    if saved is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return saved


@app.post("/api/projects/{project_id}/generate-batch", status_code=202, tags=["story"])
async def queue_story_batch(
    project_id: str, batch: int = Query(default=1, ge=1, le=10),
    use_learning_brief: bool = Query(default=False),
) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if fetch_story_bible(project_id) is None:
        raise HTTPException(status_code=409, detail="Save the Story Bible before generating.")
    if "script" not in worker.handlers:
        raise HTTPException(
            status_code=503,
            detail="Story generation is not configured. Set ASE_LLM_MODEL and ASE_LLM_BASE_URL, then restart the app.",
        )
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job(
        "script", f"Generate story batch {batch}",
        {"project_id": project_id, "batch_number": batch, "use_learning_brief": use_learning_brief},
    )
    return {"job": job, "batch": batch, "days": list(range((batch - 1) * 10 + 1, batch * 10 + 1))}


@app.post("/api/projects/{project_id}/editorial/short-script", status_code=202, tags=["editorial"])
async def queue_batch_short_script(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if "short_script" not in worker.handlers:
        raise HTTPException(status_code=503, detail="Configure ASE_LLM_MODEL and restart the app.")
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in expected):
        raise HTTPException(status_code=409, detail="Generate all ten story days first.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="Approve all ten story days first.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("short_script", f"Write Short recap for batch {batch}",
                     {"project_id": project_id, "batch_number": batch})
    return {"job": job, "batch": batch, "target_duration_seconds": "45-60"}


@app.post("/api/projects/{project_id}/editorial/long-script", status_code=202, tags=["editorial"])
async def queue_long_script(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if "long_script" not in worker.handlers:
        raise HTTPException(status_code=503, detail="Configure ASE_LLM_MODEL and restart the app.")
    days = fetch_story_days(project_id)
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in range(1, 101)):
        raise HTTPException(status_code=409, detail="Generate all 100 story days first.")
    if any(by_number[number]["status"] != "approved" for number in range(1, 101)):
        raise HTTPException(status_code=409, detail="Approve all 100 story days first.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("long_script", "Write 8-10 minute full-story film",
                     {"project_id": project_id})
    return {"job": job, "target_duration_minutes": "8-10"}


@app.get("/api/projects/{project_id}/editorial/short-script", tags=["editorial"])
async def get_batch_short_script(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    script = read_editorial_script(project_id, batch)
    return {"script": script}


@app.get("/api/projects/{project_id}/editorial/long-script", tags=["editorial"])
async def get_long_script(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    return {"script": read_editorial_script(project_id)}

@app.post("/api/projects/{project_id}/editorial/short-voiceover", status_code=202, tags=["editorial"])
async def queue_short_editorial_voiceover(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if read_editorial_script(project_id, batch) is None:
        raise HTTPException(status_code=409, detail="Generate and review the batch Short script first.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("editorial_voiceover", f"Generate Short voiceover for batch {batch}",
                     {"project_id": project_id, "script_type": "short", "batch_number": batch})
    return {"job": job, "batch": batch, "voice": "en-US-GuyNeural"}


@app.post("/api/projects/{project_id}/editorial/long-voiceover", status_code=202, tags=["editorial"])
async def queue_long_editorial_voiceover(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if read_editorial_script(project_id) is None:
        raise HTTPException(status_code=409, detail="Generate and review the long-form script first.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("editorial_voiceover", "Generate long-form film voiceover",
                     {"project_id": project_id, "script_type": "long"})
    return {"job": job, "voice": "en-US-GuyNeural"}


@app.get("/api/projects/{project_id}/editorial/short-voiceover", tags=["editorial"])
async def get_short_editorial_voiceover(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    status = editorial_voiceover_status(project_id, "short", batch)
    return {"voiceover": status, "audio_url": f"/api/projects/{project_id}/editorial/short-voiceover/audio?batch={batch}" if status else None}


@app.get("/api/projects/{project_id}/editorial/long-voiceover", tags=["editorial"])
async def get_long_editorial_voiceover(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    status = editorial_voiceover_status(project_id, "long")
    return {"voiceover": status, "audio_url": f"/api/projects/{project_id}/editorial/long-voiceover/audio" if status else None}


@app.get("/api/projects/{project_id}/editorial/short-voiceover/audio", tags=["editorial"])
async def get_short_editorial_audio(project_id: str, batch: int = Query(default=1, ge=1, le=10)):
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    status = editorial_voiceover_status(project_id, "short", batch)
    if not status:
        raise HTTPException(status_code=404, detail="Current Short voiceover is not available.")
    path = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial" / f"batch-{batch:02d}" / status["audio_file"]
    return FileResponse(path, media_type="audio/mpeg")


@app.get("/api/projects/{project_id}/editorial/long-voiceover/audio", tags=["editorial"])
async def get_long_editorial_audio(project_id: str):
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    status = editorial_voiceover_status(project_id, "long")
    if not status:
        raise HTTPException(status_code=404, detail="Current long-form voiceover is not available.")
    path = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial" / status["audio_file"]
    return FileResponse(path, media_type="audio/mpeg")

@app.post("/api/projects/{project_id}/editorial/short-video", status_code=202, tags=["editorial"])
async def queue_editorial_short_video(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if read_editorial_script(project_id, batch) is None:
        raise HTTPException(status_code=409, detail="Generate and review the batch Short script first.")
    if not editorial_voiceover_status(project_id, "short", batch):
        raise HTTPException(status_code=409, detail="Generate the current Short voiceover first.")
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {item["day_number"]: item for item in days}
    if set(by_number) != set(expected) or any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="All ten source days must remain approved.")
    if len(fetch_scene_plans(project_id, batch)) != 10:
        raise HTTPException(status_code=409, detail="Build shot lists for all ten days first.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("editorial_video", f"Assemble final Short for batch {batch}",
                     {"project_id": project_id, "script_type": "short", "batch_number": batch})
    return {"job": job, "batch": batch, "format": "1080x1920", "target": "one final batch Short"}


@app.post("/api/projects/{project_id}/editorial/long-video", status_code=202, tags=["editorial"])
async def queue_editorial_long_video(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if read_editorial_script(project_id) is None:
        raise HTTPException(status_code=409, detail="Generate and review the full-film script first.")
    if not editorial_voiceover_status(project_id, "long"):
        raise HTTPException(status_code=409, detail="Generate the current film voiceover first.")
    days = fetch_story_days(project_id)
    by_number = {item["day_number"]: item for item in days}
    if set(by_number) != set(range(1, 101)) or any(by_number[number]["status"] != "approved" for number in range(1, 101)):
        raise HTTPException(status_code=409, detail="All 100 source days must remain approved.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("editorial_video", "Assemble final 8-10 minute survival film",
                     {"project_id": project_id, "script_type": "long"})
    return {"job": job, "format": "1920x1080", "target": "one final 8-10 minute film"}


@app.get("/api/projects/{project_id}/editorial/short-video", tags=["editorial"])
async def get_editorial_short_video(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    folder = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial" / f"batch-{batch:02d}"
    manifest_path = folder / "video-manifest.json"
    if not manifest_path.is_file():
        return {"video": None, "video_url": None}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {"video": data, "video_url": f"/api/projects/{project_id}/editorial/short-video/file?batch={batch}"}


@app.get("/api/projects/{project_id}/editorial/long-video", tags=["editorial"])
async def get_editorial_long_video(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    folder = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial"
    manifest_path = folder / "video-manifest.json"
    if not manifest_path.is_file():
        return {"video": None, "video_url": None}
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return {"video": data, "video_url": f"/api/projects/{project_id}/editorial/long-video/file"}


@app.get("/api/projects/{project_id}/editorial/short-video/file", tags=["editorial"])
async def get_editorial_short_video_file(project_id: str, batch: int = Query(default=1, ge=1, le=10)):
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    path = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial" / f"batch-{batch:02d}" / "batch-short.mp4"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Final Short is not available.")
    return FileResponse(path, media_type="video/mp4")


@app.get("/api/projects/{project_id}/editorial/long-video/file", tags=["editorial"])
async def get_editorial_long_video_file(project_id: str):
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    path = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial" / "full-film.mp4"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Final film is not available.")
    return FileResponse(path, media_type="video/mp4")


@app.post("/api/projects/{project_id}/voiceover", status_code=202, tags=["media"])
async def queue_voiceover(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in expected):
        raise HTTPException(status_code=409, detail="Generate all ten story days before voiceover.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="Approve all ten story days before voiceover.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("voiceover", f"Generate voiceover for batch {batch}",
                     {"project_id": project_id, "batch_number": batch})
    return {"job": job, "batch": batch, "voice": "en-US-GuyNeural"}


@app.post("/api/projects/{project_id}/sound-effects", status_code=202, tags=["media"])
async def queue_sound_effects(project_id: str, settings: SoundEffectsRequest = SoundEffectsRequest(), batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in expected):
        raise HTTPException(status_code=409, detail="Generate all ten story days before sound design.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="Approve all ten story days before sound design.")
    voice_dir = __import__("pathlib").Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / f"batch-{batch:02d}" / "voice"
    if not (voice_dir / "manifest.json").is_file():
        raise HTTPException(status_code=409, detail="Generate the voiceover batch before adding sound effects.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    if settings.effects_gain > settings.voice_gain * 0.35:
        raise HTTPException(status_code=422, detail="Effects must remain at least 9 dB below the narration level.")
    job = create_job("sound_effects", f"Design sound effects for batch {batch}",
                     {"project_id": project_id, "batch_number": batch,
                      "voice_gain": settings.voice_gain, "effects_gain": settings.effects_gain})
    return {"job": job, "batch": batch, "effects_gain": settings.effects_gain,
            "voice_gain": settings.voice_gain, "ducking": True}


@app.post("/api/projects/{project_id}/scene-plans", tags=["production"])
async def create_batch_scene_plans(
    project_id: str, batch: int = Query(default=1, ge=1, le=10)
) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in expected):
        raise HTTPException(status_code=409, detail="Generate all ten story days before building shot lists.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="Approve all ten story days before building shot lists.")
    plans = []
    for number in expected:
        try:
            plan = build_scene_plan(by_number[number])
        except ValueError as error:
            raise HTTPException(status_code=409, detail=f"Day {number}: {error}") from error
        saved = save_scene_plan(project_id, number, plan)
        if saved is not None:
            plans.append(saved)
    return {
        "project_id": project_id, "batch": batch,
        "days_planned": len(plans),
        "scene_count": sum(plan["scene_count"] for plan in plans),
        "estimated_duration_seconds": round(sum(plan["estimated_duration_seconds"] for plan in plans), 1),
        "plans": plans,
    }


@app.get("/api/projects/{project_id}/scene-plans", tags=["production"])
async def list_scene_plans(
    project_id: str, batch: int | None = Query(default=None, ge=1, le=10)
) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    items = fetch_scene_plans(project_id, batch)
    return {"items": items, "total_days": len(items),
            "scene_count": sum(item["scene_count"] for item in items)}


@app.post("/api/projects/{project_id}/images", status_code=202, tags=["media"])
async def queue_batch_images(
    project_id: str, batch: int = Query(default=1, ge=1, le=10)
) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if "images" not in worker.handlers:
        raise HTTPException(
            status_code=503,
            detail="Image generation is not configured. Set ASE_IMAGE_MODEL and ASE_IMAGE_API_KEY in the local .env file, then restart the app.",
        )
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in expected):
        raise HTTPException(status_code=409, detail="Generate all ten story days before image generation.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="Approve all ten story days before image generation.")
    plans = fetch_scene_plans(project_id, batch)
    if len(plans) != 10 or any(not plan.get("scenes") for plan in plans):
        raise HTTPException(status_code=409, detail="Build shot lists for all ten days before image generation.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("images", f"Generate images for batch {batch}",
                     {"project_id": project_id, "batch_number": batch})
    return {"job": job, "batch": batch, "scene_count": sum(plan["scene_count"] for plan in plans),
            "output": "Local AutoSurvivalEngine project folder"}


@app.post("/api/projects/{project_id}/render-video", status_code=202, tags=["media"])
async def queue_video_render(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if not Path.home().joinpath("AppData", "Local", "AutoSurvivalEngine", "projects",
                                project_id, f"batch-{batch:02d}", "voice", "manifest.json").is_file():
        raise HTTPException(status_code=409, detail="Generate the voiceover batch before rendering.")
    days = fetch_story_days(project_id, batch)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1))
    by_number = {day["day_number"]: day for day in days}
    if any(number not in by_number for number in expected):
        raise HTTPException(status_code=409, detail="Generate all ten story days before rendering.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise HTTPException(status_code=409, detail="Approve all ten story days before rendering.")
    plans = fetch_scene_plans(project_id, batch)
    if len(plans) != 10 or any(not plan.get("scenes") for plan in plans):
        raise HTTPException(status_code=409, detail="Build shot lists for all ten days before rendering.")
    for plan in plans:
        for scene in plan["scenes"]:
            image_name = scene.get("image_file", "")
            if scene.get("asset_status") != "generated" or not re.fullmatch(
                r"day-\d{3}-shot-\d{2}\.(png|jpg)", image_name
            ):
                raise HTTPException(status_code=409, detail="Generate all shot images before rendering.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("video", f"Render vertical clips for batch {batch}",
                     {"project_id": project_id, "batch_number": batch})
    return {"job": job, "batch": batch, "format": "1080x1920",
            "outputs": "10 separate daily clips; not yet the combined batch Short"}


@app.get("/api/projects/{project_id}/videos", tags=["media"])
async def list_rendered_videos(project_id: str, batch: int = Query(default=1, ge=1, le=10)) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    manifest = (Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" /
                "projects" / project_id / f"batch-{batch:02d}" / "video" / "manifest.json")
    if not manifest.is_file():
        return {"items": [], "total": 0}
    data = json.loads(manifest.read_text(encoding="utf-8"))
    return {"items": data.get("items", []), "total": len(data.get("items", [])),
            "format": data.get("format")}


@app.get("/api/projects/{project_id}/videos/{video_name}", tags=["media"])
async def get_rendered_video(project_id: str, video_name: str,
                             batch: int = Query(default=1, ge=1, le=10)):
    if not re.fullmatch(r"day-\d{3}-vertical\.mp4", video_name):
        raise HTTPException(status_code=400, detail="Invalid video asset name.")
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    video_path = (Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" /
                  "projects" / project_id / f"batch-{batch:02d}" / "video" / video_name)
    if not video_path.is_file():
        raise HTTPException(status_code=404, detail="Video asset not found.")
    return FileResponse(video_path, media_type="video/mp4")


@app.get("/api/projects/{project_id}/images/{image_name}", tags=["media"])
async def get_project_image(
    project_id: str, image_name: str, batch: int = Query(default=1, ge=1, le=10)
):
    if not re.fullmatch(r"day-\d{3}-shot-\d{2}\.(png|jpg)", image_name):
        raise HTTPException(status_code=400, detail="Invalid image asset name.")
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    image_path = (
        Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" /
        "projects" / project_id / f"batch-{batch:02d}" / "images" / image_name
    )
    if not image_path.is_file():
        raise HTTPException(status_code=404, detail="Image asset not found.")
    return FileResponse(image_path, media_type="image/png" if image_path.suffix == ".png" else "image/jpeg")


@app.get("/api/projects/{project_id}/story-days", tags=["story"])
async def get_project_story_days(
    project_id: str, batch: int | None = Query(default=None, ge=1, le=10)
) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    items = fetch_story_days(project_id, batch)
    return {"items": items, "total": len(items), "batch": batch}


@app.put("/api/projects/{project_id}/story-days/{day_number}", tags=["story"])
async def put_project_story_day(project_id: str, day_number: int, day: StoryDayUpdate) -> dict:
    if not 1 <= day_number <= 100:
        raise HTTPException(status_code=422, detail="day_number must be between 1 and 100.")
    try:
        saved = save_story_day(
            project_id, day_number, day.title, day.narration, day.visual_prompts, day.status
        )
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    if saved is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return saved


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


@app.get("/api/youtube/status", tags=["youtube"])
async def youtube_connection_status() -> dict:
    try:
        return youtube_integration.channel_status()
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"YouTube connection could not be checked: {exc}") from exc


@app.post("/api/youtube/connect", tags=["youtube"])
async def youtube_connect() -> dict:
    try:
        return {"authorization_url": youtube_integration.begin_authorization(),
                "scopes": ["YouTube channel read-only", "YouTube Analytics read-only"]}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not start Google authorization: {exc}") from exc


@app.get("/api/youtube/oauth/callback", tags=["youtube"])
async def youtube_oauth_callback(code: str | None = None, state: str | None = None, error: str | None = None):
    from fastapi.responses import HTMLResponse
    if error:
        return HTMLResponse("<h2>YouTube connection was not approved.</h2><p>You can close this tab and try again.</p>", status_code=400)
    if not code or not state:
        raise HTTPException(status_code=400, detail="Google callback is missing its authorization code or state.")
    try:
        result = youtube_integration.complete_authorization(code, state)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"YouTube authorization failed: {exc}") from exc
    import html
    title = result.get("channel", {}).get("title", "YouTube channel") if result.get("connected") else "YouTube"
    return HTMLResponse(f"<h2>Connected: {html.escape(title)}</h2><p>You can close this tab and return to Auto Survival Engine.</p>")


@app.delete("/api/youtube/connection", tags=["youtube"])
async def youtube_disconnect() -> dict:
    try:
        youtube_integration.disconnect()
        return {"connected": False}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Could not remove the saved YouTube token: {exc}") from exc


@app.get("/api/youtube/analytics", tags=["youtube"])
async def youtube_analytics(days: int = Query(default=28, ge=7, le=90)) -> dict:
    try:
        return youtube_integration.analytics_summary(days)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"YouTube Analytics request failed: {exc}") from exc



@app.get("/api/youtube/learning/brief", tags=["youtube"])
async def youtube_learning_brief() -> dict:
    try:
        return build_learning_brief()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/youtube/learning", tags=["youtube"])
async def youtube_learning(days: int = Query(default=28, ge=7, le=90)) -> dict:
    try:
        return performance_report(days)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"YouTube performance analysis failed: {exc}") from exc


@app.post("/api/research/competitors", tags=["research"])
async def run_competitor_research(request: CompetitorResearchRequest) -> dict:
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused; resume it before research.")
    if any(not query.strip() or len(query) > 120 for query in request.queries):
        raise HTTPException(status_code=422, detail="Each search phrase must contain 1–120 characters.")
    try:
        return research_competitors(request.queries, request.max_results)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"YouTube competitor research failed: {exc}") from exc


@app.get("/api/research/competitors", tags=["research"])
async def list_competitor_research(limit: int = Query(default=10, ge=1, le=30)) -> dict:
    items = fetch_research_runs(limit)
    return {"items": items, "total": len(items)}

@app.post("/api/intelligence/niches/discover", tags=["intelligence"])
async def run_niche_discovery(max_results: int = Query(default=5, ge=5, le=25)) -> dict:
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused; resume it before research.")
    try:
        return discover_niches(max_results=max_results)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Niche discovery failed: {exc}") from exc


@app.post("/api/intelligence/niches/{niche_id}/deep-dive", tags=["intelligence"])
async def run_niche_deep_dive(
    niche_id: str,
    max_results: int = Query(default=10, ge=5, le=25),
) -> dict:
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused; resume it before research.")
    try:
        return deep_dive_niche(niche_id=niche_id, max_results=max_results)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Niche deep dive failed: {exc}") from exc


@app.post("/api/intelligence/niches/{niche_id}/sub-niche", tags=["intelligence"])
async def run_sub_niche_research(
    niche_id: str,
    phrase: str = Query(min_length=3, max_length=60),
    max_results: int = Query(default=10, ge=5, le=25),
) -> dict:
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused; resume it before research.")
    try:
        return research_subniche(niche_id=niche_id, phrase=phrase, max_results=max_results)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Sub-niche research failed: {exc}") from exc


@app.get("/api/intelligence/trends", tags=["intelligence"])
async def get_independent_trend_signals(months: int = Query(default=24, ge=12, le=60)) -> dict:
    try:
        result = collect_independent_trends(months=months)
        scan_id = save_trend_scan(result)
        return {"id": scan_id, **result}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Independent trend collection failed: {exc}") from exc


@app.get("/api/intelligence/market-outlook", tags=["intelligence"])
async def get_market_outlook() -> dict:
    """Build a cross-source outlook from saved scans without consuming API quota."""
    return build_market_outlook(
        niche_scans=fetch_niche_scans(limit=20),
        trend_scans=fetch_trend_scans(limit=50),
    )


@app.get("/api/intelligence/decision-brief", tags=["intelligence"])
async def get_niche_decision_brief() -> dict:
    """Build a cautious next-research queue from saved scans without consuming API quota."""
    return build_decision_brief(
        niche_scans=fetch_niche_scans(limit=50),
        trend_scans=fetch_trend_scans(limit=50),
    )


@app.get("/api/intelligence/pilot-blueprint", tags=["intelligence"])
async def get_pilot_blueprint(
    niche_id: str = Query(min_length=1, max_length=80),
    phrase: str = Query(min_length=3, max_length=60),
) -> dict:
    """Build a creator-side validation pilot from an exact saved sub-niche scan."""
    normalized = " ".join(phrase.split()).casefold()
    scans = fetch_niche_scans(limit=50)
    for item in scans:
        result = item.get("result", {})
        if (result.get("scan_type") == "sub-niche"
                and result.get("niche_id") == niche_id
                and " ".join(str(result.get("sub_niche_phrase", "")).split()).casefold() == normalized):
            try:
                return build_pilot_blueprint({**result, "id": item.get("id")})
            except ValueError as exc:
                raise HTTPException(status_code=409, detail=str(exc)) from exc
    raise HTTPException(status_code=404, detail="No matching saved sub-niche scan. Run and save that sub-niche research first.")


@app.get("/api/intelligence/trends/history", tags=["intelligence"])
async def list_independent_trend_history(limit: int = Query(default=20, ge=1, le=50)) -> dict:
    items = fetch_trend_scans(limit)
    return {"items": items, "total": len(items)}


@app.get("/api/intelligence/niches/history", tags=["intelligence"])
async def list_niche_discovery_runs(limit: int = Query(default=10, ge=1, le=20)) -> dict:
    items = fetch_niche_scans(limit)
    return {"items": items, "total": len(items)}


class PilotProductionRequest(BaseModel):
    project_id: str = Field(min_length=36, max_length=36)


class PilotScriptRequest(BaseModel):
    project_id: str = Field(min_length=36, max_length=36)
    niche: str = Field(min_length=2, max_length=120)
    angle: str = Field(min_length=3, max_length=180)
    audience: str = Field(min_length=3, max_length=180)
    content_format: Literal["short", "long"] = "short"
    evidence: dict = Field(default_factory=dict)
    sources: list[dict] = Field(default_factory=list, max_length=20)


@app.post("/api/editorial/pilot-script", status_code=202, tags=["editorial"])
async def queue_pilot_script(request: PilotScriptRequest) -> dict:
    if not any(item["id"] == request.project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if "pilot_script" not in worker.handlers:
        raise HTTPException(status_code=503, detail="Configure ASE_LLM_MODEL and restart the app.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    job = create_job("pilot_script", "Generate niche pilot script",
                     request.model_dump())
    return {"job": job, "status": "queued", "human_review_required": True}


@app.get("/api/projects/{project_id}/pilot-script", tags=["editorial"])
async def get_pilot_script(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    return {"script": read_pilot_script(project_id)}


@app.post("/api/projects/{project_id}/pilot-script/approve", tags=["editorial"])
async def approve_project_pilot_script(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        script = approve_pilot_script(project_id)
    except PilotProductionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"script": script, "approved_for_production": True}


@app.post("/api/editorial/pilot-production", status_code=202, tags=["production"])
async def queue_pilot_production(request: PilotProductionRequest) -> dict:
    if not any(item["id"] == request.project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    if get_setting("automation_paused", "false") == "true":
        raise HTTPException(status_code=409, detail="Automation is paused.")
    try:
        script = read_pilot_script(request.project_id)
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not script or script.get("status") != "approved-for-production":
        raise HTTPException(status_code=409, detail="Approve the pilot script before production.")
    if not image_is_configured():
        raise HTTPException(status_code=503, detail="Configure ASE_IMAGE_MODEL and ASE_IMAGE_API_KEY.")
    job = create_job("pilot_production", "Render approved niche pilot",
                     {"project_id": request.project_id})
    return {"job": job, "human_review_required": True}


@app.get("/api/projects/{project_id}/pilot-production/video", tags=["production"])
async def get_pilot_production_video(project_id: str):
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        manifest = read_pilot_production(project_id)
    except PilotProductionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    if not manifest:
        raise HTTPException(status_code=404, detail="Pilot production has not completed.")
    filename = manifest.get("video_file")
    if not isinstance(filename, str) or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Rendered video is unavailable.")
    video_path = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "pilot" / filename
    if not video_path.is_file() or video_path.stat().st_size == 0:
        raise HTTPException(status_code=404, detail="Rendered video file is missing.")
    return FileResponse(video_path, media_type="video/mp4", filename=filename)


@app.get("/api/projects/{project_id}/pilot-production", tags=["production"])
async def get_pilot_production(project_id: str) -> dict:
    if not any(item["id"] == project_id for item in fetch_projects(limit=500)):
        raise HTTPException(status_code=404, detail="Project not found.")
    try:
        production = read_pilot_production(project_id)
    except PilotProductionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {"production": production}


@app.post("/api/editorial/audit", tags=["editorial"])
async def audit_editorial_content(request: EditorialAuditRequest) -> dict:
    """Run deterministic structure and source-traceability checks before production."""
    try:
        return audit_editorial_package(request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/publishing/drafts", tags=["publishing"])
async def list_publishing_drafts(limit: int = Query(default=50, ge=1, le=200)) -> dict:
    items = publishing.list_drafts(limit)
    return {"items": items, "total": len(items), "upload_enabled": False,
            "notice": "Approval stages a file for manual upload; this application does not upload to YouTube."}

@app.post("/api/publishing/drafts", status_code=201, tags=["publishing"])
async def create_publishing_draft(request: PublishingDraftCreate) -> dict:
    try:
        draft = publishing.create_draft(request.project_id, request.content_type, request.batch_number, request.title, request.description)
        return {"draft": draft, "video_url": "/api/publishing/drafts/" + draft["id"] + "/video", "upload_enabled": False}
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.post("/api/publishing/drafts/{draft_id}/status", tags=["publishing"])
async def update_publishing_draft_status(draft_id: str, update: PublishingDraftStatus) -> dict:
    try:
        draft = publishing.set_draft_status(draft_id, update.status)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if draft is None:
        raise HTTPException(status_code=404, detail="Publishing draft not found.")
    if draft["status"] == "pending_review":
        raise HTTPException(status_code=409, detail="Draft is no longer awaiting review.")
    return {"draft": draft, "upload_enabled": False}

@app.get("/api/publishing/drafts/{draft_id}/video", tags=["publishing"])
async def get_publishing_draft_video(draft_id: str):
    try:
        path = publishing.draft_video_path(draft_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Draft video is unavailable.")
    return FileResponse(path, media_type="video/mp4", filename=path.name)

@app.get("/api/publishing/calendar", tags=["publishing"])
async def get_publishing_calendar(limit: int = Query(default=200, ge=1, le=500)) -> dict:
    items = publishing.list_calendar_items(limit)
    return {"items": items, "total": len(items),
            "timezone_note": "scheduled_at is stored in UTC; schedule_timezone records the display timezone.",
            "publishing_enabled": False}

@app.post("/api/publishing/drafts/{draft_id}/schedule", tags=["publishing"])
async def schedule_publishing_draft(draft_id: str, update: PublishingScheduleUpdate) -> dict:
    try:
        draft = publishing.schedule_draft(draft_id, update.scheduled_at, update.timezone)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if draft is None:
        raise HTTPException(status_code=404, detail="Publishing draft not found.")
    return {"draft": draft, "publishing_enabled": False,
            "notice": "This is a planning reminder only; no YouTube upload is scheduled."}

@app.delete("/api/publishing/drafts/{draft_id}/schedule", tags=["publishing"])
async def unschedule_publishing_draft(draft_id: str) -> dict:
    draft = publishing.unschedule_draft(draft_id)
    if draft is None:
        raise HTTPException(status_code=404, detail="Publishing draft not found.")
    return {"draft": draft, "publishing_enabled": False}

@app.get("/api/media", tags=["media"])
async def list_media_assets(
    project_id: str | None = None,
    kind: Literal["all", "image", "audio", "video"] = "all",
    limit: int = Query(default=200, ge=1, le=500),
) -> dict:
    try:
        return media_library.scan_assets(project_id=project_id, kind=kind, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

@app.get("/api/media/{asset_id}/file", tags=["media"])
async def get_media_asset_file(asset_id: str):
    path = media_library.get_asset_path(asset_id)
    if path is None or not path.is_file():
        raise HTTPException(status_code=404, detail="Media asset not found.")
    media_type = media_library.ALLOWED_EXTENSIONS.get(path.suffix.lower())
    if media_type == "image":
        from mimetypes import guess_type
        content_type = guess_type(path.name)[0] or "application/octet-stream"
    elif media_type == "video":
        content_type = "video/mp4"
    else:
        content_type = "audio/mpeg" if path.suffix.lower() == ".mp3" else "audio/wav"
    return FileResponse(path, media_type=content_type, filename=path.name)
