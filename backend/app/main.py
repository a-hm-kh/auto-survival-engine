"""Local-first production MVP API and browser workspace."""
from __future__ import annotations
import html, json, re, shutil, uuid, threading
from pathlib import Path
from typing import Literal
import edge_tts
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from engine.production.blueprint import build_blueprint
from engine.production.scene_renderer import render_storyboard
from engine.production.video_export import assemble_video, fit_scene_durations_to_audio, probe_media_duration
from engine.production.sound_design import generate_effects_track
from engine.production.quality_gate import validate_production
from engine.production.scene_planner import plan_scenes
from engine.production.thumbnail_engine import render_thumbnail_variants
from engine.production import thumbnail_learning
from engine.production.thumbnail_strategy import build_thumbnail_strategy

ROOT=Path(__file__).resolve().parents[2]
WORKSPACE=ROOT/"workspace"
STATIC=Path(__file__).resolve().parent/"static"
WORKSPACE.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="Auto Survival Engine",version="0.1.0")

_learning_stop = threading.Event()
_learning_thread: threading.Thread | None = None

@app.on_event("startup")
def start_channel_learning_worker():
    global _learning_thread
    _learning_stop.clear()
    _learning_thread = threading.Thread(
        target=youtube_channel.learning_worker, args=(_learning_stop,),
        name="youtube-channel-learning", daemon=True)
    _learning_thread.start()

@app.on_event("shutdown")
def stop_channel_learning_worker():
    _learning_stop.set()

app.mount("/workspace",StaticFiles(directory=WORKSPACE),name="workspace")
@app.middleware("http")
async def restrict_local_browser_origins(request, call_next):
    origin = request.headers.get("origin")
    if origin and origin not in {"http://127.0.0.1:8765", "http://localhost:8765"}:
        return JSONResponse(status_code=403, content={"detail": "Requests must originate from the local studio"})
    return await call_next(request)



from backend.app import integrations, research, youtube_channel, niche_intelligence, trend_sources

class ApiKeyRequest(BaseModel):
    api_key: str = Field(min_length=12, max_length=512)
class CompetitorRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    max_videos: int = Field(default=25, ge=5, le=50)
class DiscoveryRequest(BaseModel):
    max_videos: int = Field(default=15, ge=5, le=25)
    timezone: str = Field(default="UTC", max_length=80)
class ScriptRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=300)
    format: Literal["short", "long"] = "short"
    target_minutes: int = Field(default=6, ge=2, le=30)
    tone: str = Field(default="curious, cinematic, clear", max_length=120)

@app.get("/api/integrations")
def list_integrations():
    try:
        return {"providers": integrations.configured_providers()}
    except Exception as exc:
        raise HTTPException(503, f"Secure credential storage is unavailable: {exc}") from exc

@app.put("/api/integrations/{provider}")
def put_integration(provider: str, payload: ApiKeyRequest):
    try:
        integrations.save_api_key(provider, payload.api_key)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, f"Could not store the key in the operating-system credential vault: {exc}") from exc
    return {"saved": True, "provider": provider}


@app.post("/api/integrations/{provider}/test")
def test_integration(provider: str):
    try:
        return research.test_integration(provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Integration test failed: {exc}") from exc

@app.delete("/api/integrations/{provider}")
def remove_integration(provider: str):
    try:
        integrations.delete_api_key(provider)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, f"Could not remove the key from the operating-system credential vault: {exc}") from exc
    return {"deleted": True, "provider": provider}

@app.post("/api/research/competitors")
def research_competitors(payload: CompetitorRequest):
    try:
        return research.competitor_analysis(payload.query, payload.max_videos)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"YouTube competitor research failed: {exc}") from exc

@app.post("/api/research/script")
def generate_script(payload: ScriptRequest):
    try:
        script = research.write_script(payload.topic, payload.format,
                                       payload.target_minutes, payload.tone)
        return {"topic": payload.topic, "format": payload.format, "script": script}
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Gemini script generation failed: {exc}") from exc


@app.post("/api/research/discover")
def discover_topics(payload: DiscoveryRequest):
    try:
        return research.discover_topic_demand(payload.max_videos, payload.timezone)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Automatic topic discovery failed: {exc}") from exc

@app.get("/api/intelligence/niches/history")
def niche_research_history(limit: int = 10):
    try:
        return niche_intelligence.history(limit)
    except Exception as exc:
        raise HTTPException(500, f"Could not load niche research history: {exc}") from exc


@app.post("/api/intelligence/niches/discover")
def discover_niches(max_results: int = 5):
    try:
        return niche_intelligence.discover(max_results)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Niche discovery failed: {exc}") from exc


@app.post("/api/intelligence/niches/{niche_id}/deep-dive")
def deep_dive_niche(niche_id: str, max_results: int = 10):
    try:
        return niche_intelligence.deep_dive(niche_id, max_results)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Niche deep-dive failed: {exc}") from exc


@app.get("/api/intelligence/trends")
def independent_niche_trends(months: int = 24):
    try:
        return trend_sources.collect_independent_trends(months)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Independent trend collection failed: {exc}") from exc


@app.post("/api/research/demand")
def research_topic_demand(payload: CompetitorRequest):
    try:
        return research.topic_demand(payload.query, payload.max_videos)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"YouTube topic-demand research failed: {exc}") from exc



class YouTubeOAuthClientRequest(BaseModel):
    client_id: str = Field(min_length=10, max_length=512)
    client_secret: str = Field(min_length=8, max_length=512)
class AutoPublishRequest(BaseModel):
    enabled: bool
class YouTubePublishRequest(BaseModel):
    project_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    title: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=5000)
    tags: list[str] = Field(default_factory=list, max_length=30)
    scheduled_at: str
    category_id: str = Field(default="27", max_length=8)
class YouTubeVideoUpdateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=5000)
    tags: list[str] | None = Field(default=None, max_length=30)
class YouTubeThumbnailRequest(BaseModel):
    project_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    variant: Literal["curiosity", "contrast", "minimal"]
class LearningSyncRequest(BaseModel):
    days: int = Field(default=90, ge=28, le=365)
    timezone: str = Field(default="UTC", max_length=80)
class ThumbnailStrategyRequest(BaseModel):
    competitor_patterns: list[dict] = Field(default_factory=list, max_length=100)

class BlueprintRequest(BaseModel):
    title:str=Field(min_length=1,max_length=160)
    narration:str=Field(min_length=20,max_length=30000)
    format:Literal["short","long"]="short"
    words_per_scene:int=Field(default=24,ge=5,le=100)
class VoiceRequest(BaseModel):
    voice:str="en-US-AriaNeural"
    rate:str="+0%"
    pitch:str="+0Hz"
class RenderRequest(BaseModel):
    music_gain:float=Field(default=.16,ge=0,le=.5)
    effects_gain:float=Field(default=.12,ge=0,le=.35)
    fps:int=Field(default=30,ge=24,le=60)
    auto_upload_after_render: bool = False
    publish_description: str = Field(default="", max_length=5000)
    publish_tags: list[str] = Field(default_factory=list, max_length=30)
    timezone: str = Field(default="UTC", max_length=80)
    fallback_scheduled_at: str | None = None

def _project_path(project_id:str)->Path:
    if not re.fullmatch(r"[a-f0-9]{32}",project_id):
        raise HTTPException(400,"Invalid project ID")
    path=WORKSPACE/project_id
    if not path.is_dir(): raise HTTPException(404,"Project not found")
    return path

@app.get("/",response_class=HTMLResponse)
def home(): return (STATIC/"index.html").read_text(encoding="utf-8")
@app.get("/api/health")
def health(): return {"status":"ok","ffmpeg":shutil.which("ffmpeg") is not None}


@app.get("/api/projects")
def list_projects():
    projects = []
    for folder in sorted((p for p in WORKSPACE.iterdir() if p.is_dir()),
                         key=lambda p: p.stat().st_mtime, reverse=True):
        blueprint = folder / "blueprint.json"
        if not blueprint.exists():
            continue
        try:
            data = json.loads(blueprint.read_text(encoding="utf-8"))
            projects.append({"project_id": folder.name, "title": data.get("title", "Untitled"),
                             "format": data.get("format", ""),
                             "video_ready": (folder / "final.mp4").exists()})
        except (OSError, json.JSONDecodeError):
            continue
    return {"projects": projects[:100]}

@app.post("/api/projects")
def create_project(payload:BlueprintRequest):
    project_id=uuid.uuid4().hex; project=WORKSPACE/project_id
    project.mkdir(parents=True,exist_ok=False)
    data=build_blueprint(payload.title,payload.narration,video_format=payload.format,
                         words_per_scene=payload.words_per_scene).to_dict()
    (project/"blueprint.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    previews=render_storyboard(data,project/"storyboard",width=540 if payload.format=="short" else 960,
                               height=960 if payload.format=="short" else 540)
    return {"project_id":project_id,"blueprint":data,
            "preview_urls":[f"/workspace/{project_id}/storyboard/{p.name}" for p in previews]}


@app.get("/api/youtube/status")
def youtube_status(refresh: bool = False):
    return youtube_channel.oauth_status(refresh=refresh)

@app.put("/api/youtube/oauth-client")
def save_youtube_oauth_client(payload: YouTubeOAuthClientRequest):
    try:
        youtube_channel.save_oauth_client(payload.client_id, payload.client_secret)
        return {"saved": True}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.post("/api/youtube/oauth/start")
def start_youtube_oauth():
    try:
        return youtube_channel.start_oauth()
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.get("/api/youtube/oauth/callback", response_class=HTMLResponse)
def youtube_oauth_callback(code: str = "", state: str = "", error: str = ""):
    if error:
        return HTMLResponse("<h2>YouTube connection was not completed.</h2><p>Return to the local studio and try again.</p>", status_code=400)
    try:
        result = youtube_channel.complete_oauth(code, state)
        title = html.escape(result["channel"].get("title", "your channel"))
        return HTMLResponse(f"<h2>YouTube connected successfully</h2><p>Connected channel: {title}</p><p>You can close this tab and return to Auto Survival Engine.</p>")
    except Exception as exc:
        return HTMLResponse(f"<h2>YouTube connection failed</h2><p>{html.escape(str(exc))}</p><p>Return to the local studio and try again.</p>", status_code=400)

@app.post("/api/youtube/disconnect")
def disconnect_youtube():
    return youtube_channel.disconnect()


@app.put("/api/youtube/auto-upload")
def set_youtube_auto_upload(payload: AutoPublishRequest):
    try:
        return youtube_channel.set_auto_upload_after_render(payload.enabled)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.put("/api/youtube/auto-publish")
def set_youtube_auto_publish(payload: AutoPublishRequest):
    return youtube_channel.set_auto_publish_enabled(payload.enabled)

@app.post("/api/youtube/publish")
def publish_youtube_video(payload: YouTubePublishRequest):
    project = _project_path(payload.project_id)
    video = project / "final.mp4"
    if not video.exists():
        raise HTTPException(400, "Render the MP4 before scheduling publication.")
    try:
        return youtube_channel.upload_scheduled_video(
            video, payload.title, payload.description, payload.tags,
            payload.scheduled_at, payload.category_id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"YouTube upload failed: {exc}") from exc



@app.post("/api/youtube/learning/analyze")
def analyze_youtube_channel(payload: LearningSyncRequest):
    try:
        return research.analyze_owned_channel(payload.days, payload.timezone)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"AI channel analysis failed: {exc}") from exc

@app.get("/api/youtube/learning/next-slot")
def suggest_youtube_publish_time(timezone: str = "UTC"):
    try:
        return youtube_channel.suggest_next_publish_time(timezone)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc

@app.get("/api/youtube/videos")
def youtube_recent_videos():
    try:
        return {"videos": youtube_channel.list_recent_videos(50)}
    except Exception as exc:
        raise HTTPException(502, f"Could not load channel videos: {exc}") from exc

@app.post("/api/youtube/learning/sync")
def sync_youtube_learning(payload: LearningSyncRequest):
    try:
        return youtube_channel.sync_channel_learning(payload.days, payload.timezone)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Channel learning sync failed: {exc}") from exc

@app.put("/api/youtube/videos/{video_id}")
def update_youtube_video(video_id: str, payload: YouTubeVideoUpdateRequest):
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
        raise HTTPException(400, "Invalid YouTube video ID")
    try:
        return youtube_channel.update_video_metadata(
            video_id, payload.title, payload.description, payload.tags)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Could not update YouTube video: {exc}") from exc


@app.post("/api/youtube/videos/{video_id}/thumbnail")
def set_youtube_video_thumbnail(video_id: str, payload: YouTubeThumbnailRequest):
    if not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
        raise HTTPException(400, "Invalid YouTube video ID")
    project = _project_path(payload.project_id)
    image = project / "thumbnails" / f"thumbnail-{payload.variant}.png"
    if not image.is_file():
        raise HTTPException(404, "Generate the selected project thumbnail first.")
    try:
        result = youtube_channel.upload_custom_thumbnail(video_id, image)
        try:
            blueprint = json.loads((project / "blueprint.json").read_text(encoding="utf-8"))
            thumbnail_learning.record_applied_thumbnail(
                video_id, payload.project_id, payload.variant, blueprint.get("title", ""))
        except Exception as exc:
            # The YouTube update has already succeeded; report ledger failure separately.
            result["learning_record_error"] = str(exc)
        return result
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Could not set YouTube thumbnail: {exc}") from exc

@app.get("/api/youtube/thumbnails/learning")
def get_thumbnail_learning():
    try:
        return thumbnail_learning.learning_summary()
    except Exception as exc:
        raise HTTPException(500, f"Could not load thumbnail learning data: {exc}") from exc


@app.post("/api/youtube/thumbnails/strategy")
def get_thumbnail_strategy(payload: ThumbnailStrategyRequest):
    try:
        return build_thumbnail_strategy(
            thumbnail_learning.learning_summary(),
            payload.competitor_patterns)
    except Exception as exc:
        raise HTTPException(500, f"Could not build thumbnail strategy: {exc}") from exc


@app.post("/api/youtube/thumbnails/learning/sync")
def sync_thumbnail_learning_reports():
    try:
        result = youtube_channel.sync_thumbnail_reach_reports()
        result["learning"] = thumbnail_learning.learning_summary()
        return result
    except Exception as exc:
        raise HTTPException(502, f"YouTube reach-report sync failed: {exc}") from exc


@app.post("/api/youtube/thumbnails/learning/import")
async def import_thumbnail_reach_report(file: UploadFile = File(...)):
    if not file.filename or Path(file.filename).suffix.lower() != ".csv":
        raise HTTPException(400, "Upload a YouTube Reporting API reach report CSV.")
    raw = await file.read()
    if not raw or len(raw) > 20 * 1024 * 1024:
        raise HTTPException(400, "CSV is empty or larger than 20 MB.")
    try:
        return thumbnail_learning.import_reach_csv(raw.decode("utf-8-sig"))
    except UnicodeDecodeError as exc:
        raise HTTPException(400, "Reach report CSV must be UTF-8 encoded.") from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"Could not import reach report: {exc}") from exc


@app.post("/api/projects/{project_id}/thumbnails")
def create_project_thumbnails(project_id: str):
    project = _project_path(project_id)
    blueprint_file = project / "blueprint.json"
    if not blueprint_file.exists():
        raise HTTPException(404, "Scene blueprint not found")
    try:
        paths = render_thumbnail_variants(
            json.loads(blueprint_file.read_text(encoding="utf-8")),
            project / "thumbnails")
        return {"thumbnails": [
            {"variant": path.stem.replace("thumbnail-", ""),
             "url": f"/workspace/{project_id}/thumbnails/{path.name}"}
            for path in paths
        ]}
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"Thumbnail generation failed: {exc}") from exc


@app.get("/api/projects/{project_id}") 
def get_project(project_id:str):
    project=_project_path(project_id); file=project/"blueprint.json"
    if not file.exists(): raise HTTPException(404,"Scene blueprint not found")
    data=json.loads(file.read_text(encoding="utf-8"))
    return {"project_id":project_id,"blueprint":data,
            "voiceover_ready":(project/"narration.mp3").exists(),
            "music_ready":(project/"music.mp3").exists(),
            "effects_ready":(project/"effects.mp3").exists(),
            "video_ready":(project/"final.mp4").exists(),
            "video_url":f"/workspace/{project_id}/final.mp4" if (project/"final.mp4").exists() else None,
            "thumbnail_urls":[f"/workspace/{project_id}/thumbnails/{p.name}" for p in sorted((project/"thumbnails").glob("thumbnail-*.png"))] if (project/"thumbnails").exists() else []}

@app.put("/api/projects/{project_id}/blueprint")
def update_blueprint(project_id:str,blueprint:dict):
    project=_project_path(project_id)
    try:
        from engine.production.blueprint import SceneBlueprint,SceneBeat
        parsed=SceneBlueprint(
            schema_version=blueprint["schema_version"],title=blueprint["title"],
            language=blueprint["language"],format=blueprint["format"],
            total_duration_seconds=blueprint["total_duration_seconds"],
            scenes=tuple(SceneBeat(**{**s,"suggested_assets":tuple(s["suggested_assets"]),
                                      "sound_cues":tuple(s["sound_cues"])}) for s in blueprint["scenes"])
        )
        parsed.validate()
    except Exception as exc: raise HTTPException(400,f"Invalid blueprint: {exc}") from exc
    data=parsed.to_dict()
    (project/"blueprint.json").write_text(json.dumps(data,indent=2),encoding="utf-8")
    render_storyboard(data,project/"storyboard",width=540 if parsed.format=="short" else 960,
                      height=960 if parsed.format=="short" else 540)
    return {"saved":True,"scene_count":len(parsed.scenes)}

@app.post("/api/projects/{project_id}/plan-scenes")
def plan_project_scenes(project_id: str):
    """Ask Gemini for a concrete shot plan; no image/video provider is called."""
    project = _project_path(project_id)
    blueprint_file = project / "blueprint.json"
    try:
        blueprint = json.loads(blueprint_file.read_text(encoding="utf-8"))
        planned = plan_scenes(blueprint, research.gemini_text)
        (project / "scene_plan.json").write_text(
            json.dumps(planned, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        blueprint_file.write_text(
            json.dumps(planned, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        previews = render_storyboard(
            planned, project / "storyboard",
            width=540 if planned.get("format") == "short" else 960,
            height=960 if planned.get("format") == "short" else 540,
        )
        return {
            "planned": True,
            "scene_count": len(planned["scenes"]),
            "scene_plan_url": f"/workspace/{project_id}/scene_plan.json",
            "preview_urls": [f"/workspace/{project_id}/storyboard/{p.name}" for p in previews],
        }
    except RuntimeError as exc:
        raise HTTPException(502, f"Gemini scene planning failed: {exc}") from exc
    except ValueError as exc:
        raise HTTPException(422, f"Scene plan rejected: {exc}") from exc
    except Exception as exc:
        raise HTTPException(500, f"Could not create scene plan: {exc}") from exc


@app.post("/api/projects/{project_id}/voiceover")
async def create_voiceover(project_id:str,payload:VoiceRequest):
    project=_project_path(project_id)
    data=json.loads((project/"blueprint.json").read_text(encoding="utf-8"))
    narration=" ".join(s["narration"] for s in data["scenes"])
    try:
        await edge_tts.Communicate(narration,payload.voice,rate=payload.rate,pitch=payload.pitch).save(str(project/"narration.mp3"))
    except Exception as exc: raise HTTPException(502,f"Voice-over generation failed: {exc}") from exc
    return {"voiceover_ready":True,"audio_url":f"/workspace/{project_id}/narration.mp3"}

async def _save_audio(project:Path,upload:UploadFile,filename:str)->str:
    if not upload.filename or Path(upload.filename).suffix.lower() not in {".mp3",".wav",".m4a",".aac",".ogg"}:
        raise HTTPException(400,"Upload MP3, WAV, M4A, AAC or OGG audio")
    content=await upload.read()
    if not content or len(content)>80*1024*1024: raise HTTPException(400,"Audio is empty or larger than 80 MB")
    (project/filename).write_bytes(content)
    return f"/workspace/{project.name}/{filename}"
@app.post("/api/projects/{project_id}/music")
async def upload_music(project_id:str,file:UploadFile=File(...)):
    return {"audio_url":await _save_audio(_project_path(project_id),file,"music.mp3")}
@app.post("/api/projects/{project_id}/effects")
async def upload_effects(project_id:str,file:UploadFile=File(...)):
    return {"audio_url":await _save_audio(_project_path(project_id),file,"effects.mp3")}

@app.post("/api/projects/{project_id}/render")
def render_project(project_id:str,payload:RenderRequest):
    project=_project_path(project_id); file=project/"blueprint.json"
    narration=project/"narration.mp3"
    if not narration.exists(): raise HTTPException(400,"Generate the voice-over before rendering")
    data=json.loads(file.read_text(encoding="utf-8"))
    try:
        narration_duration=probe_media_duration(narration)
        timed=fit_scene_durations_to_audio(data,narration_duration)
        frame_width,frame_height=(1080,1920) if data.get("format")=="short" else (1920,1080)
        quality=validate_production(
            timed,narration_duration=narration_duration,
            width=frame_width,height=frame_height,
        )
        if not quality.passed:
            raise HTTPException(422,{"message":"Export blocked by production quality gate",
                                    "errors":list(quality.errors),
                                    "warnings":list(quality.warnings)})
        automatic_effects=project/"automatic-effects.wav"
        if not (project/"effects.mp3").exists():
            generate_effects_track(timed,automatic_effects)
        effects_file=project/"effects.mp3" if (project/"effects.mp3").exists() else automatic_effects
        result=assemble_video(data,narration,project/"final.mp4",
            music_audio=project/"music.mp3" if (project/"music.mp3").exists() else None,
            effects_audio=effects_file,
            fps=payload.fps,music_gain=payload.music_gain,effects_gain=payload.effects_gain)
    except HTTPException:
        raise
    except Exception as exc: raise HTTPException(500,f"Video render failed: {exc}") from exc
    thumbnail_urls = []
    try:
        thumbnail_paths = render_thumbnail_variants(data, project / "thumbnails")
        thumbnail_urls = [f"/workspace/{project_id}/thumbnails/{path.name}" for path in thumbnail_paths]
    except Exception as exc:
        # Thumbnail failure must not discard a successfully rendered video.
        thumbnail_error = str(exc)
    else:
        thumbnail_error = None
    publication = None
    auto_upload_error = None
    if payload.auto_upload_after_render:
        try:
            settings = youtube_channel.oauth_status()
            if not settings.get("auto_upload_after_render") or not settings.get("auto_publish_enabled"):
                raise RuntimeError("Enable both automatic upload and scheduled publishing in Channel & Publishing.")
            try:
                scheduled_at = youtube_channel.suggest_next_publish_time(payload.timezone)["scheduled_at"]
            except RuntimeError:
                if not payload.fallback_scheduled_at:
                    raise
                scheduled_at = payload.fallback_scheduled_at
            publication = youtube_channel.upload_scheduled_video(
                project / "final.mp4", data["title"], payload.publish_description,
                payload.publish_tags, scheduled_at)
        except Exception as exc:
            auto_upload_error = str(exc)
    return {**result,"video_url":f"/workspace/{project_id}/final.mp4",
            "subtitle_url":f"/workspace/{project_id}/final.srt",
            "publication": publication, "auto_upload_error": auto_upload_error,
            "thumbnail_urls": thumbnail_urls, "thumbnail_error": thumbnail_error}

@app.get("/api/projects/{project_id}/video")
def download_video(project_id:str):
    video=_project_path(project_id)/"final.mp4"
    if not video.exists(): raise HTTPException(404,"Render a video first")
    return FileResponse(video,media_type="video/mp4",filename="auto-survival-video.mp4")

if __name__=="__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app",host="127.0.0.1",port=8765,reload=False)
