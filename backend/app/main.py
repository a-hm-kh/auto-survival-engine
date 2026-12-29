"""Local-first production MVP API and browser workspace."""
from __future__ import annotations
import json, re, shutil, uuid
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

ROOT=Path(__file__).resolve().parents[2]
WORKSPACE=ROOT/"workspace"
STATIC=Path(__file__).resolve().parent/"static"
WORKSPACE.mkdir(parents=True,exist_ok=True)
app=FastAPI(title="Auto Survival Engine",version="0.1.0")
app.mount("/workspace",StaticFiles(directory=WORKSPACE),name="workspace")
@app.middleware("http")
async def restrict_local_browser_origins(request, call_next):
    origin = request.headers.get("origin")
    if origin and origin not in {"http://127.0.0.1:8765", "http://localhost:8765"}:
        return JSONResponse(status_code=403, content={"detail": "Requests must originate from the local studio"})
    return await call_next(request)



from backend.app import integrations, research

class ApiKeyRequest(BaseModel):
    api_key: str = Field(min_length=12, max_length=512)
class CompetitorRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200)
    max_videos: int = Field(default=25, ge=5, le=50)
class TopicResearchRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=300)
class DiscoveryRequest(BaseModel):
    max_videos: int = Field(default=15, ge=5, le=25)
class ScriptRequest(TopicResearchRequest):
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

@app.post("/api/research/topic")
def research_topic(payload: TopicResearchRequest):
    try:
        return research.research_topic(payload.topic)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Research or source analysis failed: {exc}") from exc

@app.post("/api/research/script")
def generate_researched_script(payload: ScriptRequest):
    try:
        evidence = research.research_topic(payload.topic)
        script = research.write_script(payload.topic, evidence, payload.format,
                                       payload.target_minutes, payload.tone)
        return {"topic": payload.topic, "format": payload.format, "script": script,
                "research": evidence}
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Research-backed script generation failed: {exc}") from exc


@app.post("/api/research/discover")
def discover_topics(payload: DiscoveryRequest):
    try:
        return research.discover_topic_demand(payload.max_videos)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"Automatic topic discovery failed: {exc}") from exc

@app.post("/api/research/demand")
def research_topic_demand(payload: CompetitorRequest):
    try:
        return research.topic_demand(payload.query, payload.max_videos)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(502, f"YouTube topic-demand research failed: {exc}") from exc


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
            "video_url":f"/workspace/{project_id}/final.mp4" if (project/"final.mp4").exists() else None}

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
        timed=fit_scene_durations_to_audio(data,probe_media_duration(narration))
        automatic_effects=project/"automatic-effects.wav"
        if not (project/"effects.mp3").exists():
            generate_effects_track(timed,automatic_effects)
        effects_file=project/"effects.mp3" if (project/"effects.mp3").exists() else automatic_effects
        result=assemble_video(data,narration,project/"final.mp4",
            music_audio=project/"music.mp3" if (project/"music.mp3").exists() else None,
            effects_audio=effects_file,
            fps=payload.fps,music_gain=payload.music_gain,effects_gain=payload.effects_gain)
    except Exception as exc: raise HTTPException(500,f"Video render failed: {exc}") from exc
    return {**result,"video_url":f"/workspace/{project_id}/final.mp4","subtitle_url":f"/workspace/{project_id}/final.srt"}

@app.get("/api/projects/{project_id}/video")
def download_video(project_id:str):
    video=_project_path(project_id)/"final.mp4"
    if not video.exists(): raise HTTPException(404,"Render a video first")
    return FileResponse(video,media_type="video/mp4",filename="auto-survival-video.mp4")

if __name__=="__main__":
    import uvicorn
    uvicorn.run("backend.app.main:app",host="127.0.0.1",port=8765,reload=False)
