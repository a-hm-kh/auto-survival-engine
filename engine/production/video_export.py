"""Assemble a scene blueprint, narration and optional music/effects into MP4.

Requires Pillow and an FFmpeg build with libx264/AAC. The caller supplies narration
audio; this module does not claim to synthesize a voice.
"""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from .raster_renderer import render_scene_png
from .cartoon_renderer import scene_has_cartoon_motion
from .brick_motion import OPTIONS as BRICK_OPTIONS


def _seconds(value: float) -> str:
    return f"{max(0.0, float(value)):.3f}"


def scene_frame_schedule(duration: float, fps: int) -> list[tuple[float, float]]:
    """Return (scene-local timestamp, frame duration) pairs with exact total duration."""
    duration = float(duration)
    if duration <= 0 or fps < 1:
        raise ValueError("Duration and fps must be positive")
    frame_count = max(1, int(math.ceil(duration * fps - 1e-9)))
    schedule = []
    remaining = duration
    for index in range(frame_count):
        frame_duration = min(1.0 / fps, remaining)
        schedule.append((index / fps, frame_duration))
        remaining -= frame_duration
    return schedule


def production_frame_schedule(scene,duration,fps,brick_motion_fps=12):
    if scene.get("style_mode")=="brick_world" and scene.get("visual_type","illustration") in {"illustration","stickman","environment"}:
        from .brick_renderer import performance
        from .brick_motion import animated as brick_animated,options
        _,gesture=performance(scene)
        active=options(scene)[0]
        moving=brick_animated(scene,gesture) if active else scene_has_cartoon_motion(scene)
        if not moving:return [(0.,duration)],False
        return scene_frame_schedule(duration,min(fps,brick_motion_fps) if active else fps),True
    return scene_frame_schedule(duration,fps),scene_has_cartoon_motion(scene)


def fit_scene_durations_to_audio(blueprint: dict[str, Any], audio_duration: float) -> dict[str, Any]:
    """Scale scene timing to real narration duration without changing narration."""
    import copy
    if audio_duration <= 0:
        raise ValueError("Narration audio duration must be positive")
    result = copy.deepcopy(blueprint)
    scenes = result.get("scenes", [])
    estimated = sum(float(scene["duration_seconds"]) for scene in scenes)
    if not scenes or estimated <= 0:
        raise ValueError("Blueprint has no valid scene durations")
    for scene in scenes:
        scene["duration_seconds"] = round(float(scene["duration_seconds"]) * audio_duration / estimated, 3)
    drift = round(audio_duration - sum(float(s["duration_seconds"]) for s in scenes), 3)
    scenes[-1]["duration_seconds"] = round(float(scenes[-1]["duration_seconds"]) + drift, 3)
    result["total_duration_seconds"] = round(audio_duration, 3)
    return result


def probe_media_duration(path: str | Path, *, ffprobe: str = "ffprobe") -> float:
    if shutil.which(ffprobe) is None:
        raise FileNotFoundError("FFprobe was not found on PATH")
    completed = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=False,
    )
    if completed.returncode:
        raise RuntimeError("Could not read narration duration: " + completed.stderr[-1000:])
    try:
        duration = float(completed.stdout.strip())
    except ValueError as exc:
        raise RuntimeError("FFprobe returned an invalid media duration") from exc
    if duration <= 0:
        raise ValueError("Narration audio has no duration")
    return duration


def _write_srt(scenes: list[dict[str, Any]], output: Path) -> None:
    def stamp(seconds: float) -> str:
        milliseconds = int(round(seconds * 1000))
        hours, remainder = divmod(milliseconds, 3_600_000)
        minutes, remainder = divmod(remainder, 60_000)
        secs, millis = divmod(remainder, 1000)
        return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"
    cursor = 0.0
    rows = []
    for index, scene in enumerate(scenes, 1):
        end = cursor + float(scene["duration_seconds"])
        rows.append(f"{index}\n{stamp(cursor)} --> {stamp(end)}\n{scene['narration']}\n")
        cursor = end
    output.write_text("\n".join(rows), encoding="utf-8")


def build_audio_filter(*, has_music: bool, has_effects: bool, duration: float,
                       voice_gain: float = 1.0, music_gain: float = 0.16,
                       effects_gain: float = 0.12) -> tuple[str, str]:
    """Return FFmpeg filter_complex and final audio label."""
    chains=[f"[1:a]apad,atrim=duration={_seconds(duration)},volume={voice_gain:.3f}[voice]"]
    # FFmpeg filter outputs are single-consumer. Split the narration explicitly
    # because it is used as the sidechain for each bed and again in the final mix.
    voice_consumers = int(has_music) + int(has_effects) + 1
    if voice_consumers > 1:
        used_labels = (["voice_music"] if has_music else [])
        used_labels += (["voice_effects"] if has_effects else [])
        used_labels += ["voice_mix"]
        chains.append("[voice]asplit=" + str(voice_consumers) +
                      "".join(f"[{name}]" for name in used_labels))
        voice_for_music = "[voice_music]" if has_music else None
        voice_for_effects = "[voice_effects]" if has_effects else None
        voice_for_mix = "[voice_mix]"
    else:
        voice_for_music = voice_for_effects = None
        voice_for_mix = "[voice]"
    mix_inputs=[voice_for_mix]
    next_input=2
    if has_music:
        chains.append(
            f"[{next_input}:a]atrim=duration={_seconds(duration)},volume={music_gain:.3f}[music];"
            f"[music]{voice_for_music}sidechaincompress=threshold=0.025:ratio=8:attack=20:release=350[ducked_music]"
        )
        mix_inputs.append("[ducked_music]")
        next_input+=1
    if has_effects:
        chains.append(
            f"[{next_input}:a]atrim=duration={_seconds(duration)},volume={effects_gain:.3f}[effects];"
            f"[effects]{voice_for_effects}sidechaincompress=threshold=0.02:ratio=5:attack=10:release=220[ducked_effects]"
        )
        mix_inputs.append("[ducked_effects]")
    chains.append("".join(mix_inputs)+f"amix=inputs={len(mix_inputs)}:duration=first:dropout_transition=2,alimiter=limit=0.95[aout]")
    return ";".join(chains), "[aout]"


def assemble_video(
    blueprint: dict[str, Any],
    narration_audio: str | Path,
    output_mp4: str | Path,
    *,
    music_audio: str | Path | None = None,
    effects_audio: str | Path | None = None,
    video_format: str | None = None,
    fps: int = 30,
    voice_gain: float = 1.0,
    music_gain: float = 0.16,
    effects_gain: float = 0.12,
    ffmpeg: str = "ffmpeg",
    render_size: tuple[int,int] | None = None,
    brick_motion_fps: int = 12,
) -> dict[str, Any]:
    scenes=blueprint.get("scenes",[])
    if not scenes:
        raise ValueError("Blueprint has no scenes")
    narration=Path(narration_audio).resolve()
    if not narration.is_file():
        raise FileNotFoundError(f"Narration audio not found: {narration}")
    music=Path(music_audio).resolve() if music_audio else None
    effects=Path(effects_audio).resolve() if effects_audio else None
    if music and not music.is_file():
        raise FileNotFoundError(f"Music audio not found: {music}")
    if effects and not effects.is_file():
        raise FileNotFoundError(f"Effects audio not found: {effects}")
    if shutil.which(ffmpeg) is None:
        raise FileNotFoundError("FFmpeg was not found on PATH")
    fmt=video_format or blueprint.get("format","short")
    if fmt not in {"short","long"}:
        raise ValueError("video format must be short or long")
    width,height=(1080,1920) if fmt=="short" else (1920,1080)
    if fps<1 or fps>60:
        raise ValueError("Invalid fps")
    if type(brick_motion_fps) is not int or not 1<=brick_motion_fps<=30:
        raise ValueError("Invalid brick motion fps")
    if render_size is not None:
        if len(render_size)!=2 or any(type(v) is not int or v%2 or not 320<=v<=1920 for v in render_size):
            raise ValueError("render_size must contain two even dimensions (320–1920)")
        width,height=render_size
    out=Path(output_mp4).resolve()
    out.parent.mkdir(parents=True,exist_ok=True)
    audio_duration=probe_media_duration(narration)
    timed_blueprint=fit_scene_durations_to_audio(blueprint,audio_duration)
    scenes=[{**{key:timed_blueprint[key] for key in BRICK_OPTIONS if key in timed_blueprint},**scene}
            for scene in timed_blueprint["scenes"]]
    duration=sum(float(s["duration_seconds"]) for s in scenes)
    subtitle_path=out.with_suffix(".srt")
    _write_srt(scenes,subtitle_path)
    with tempfile.TemporaryDirectory(prefix="auto-survival-") as temp:
        work=Path(temp)
        concat=work/"scenes.txt"
        entries=[]
        rendered_frames=0
        for index,scene in enumerate(scenes):
            scene_duration = float(scene["duration_seconds"])
            schedule,animated=production_frame_schedule(scene,scene_duration,fps,brick_motion_fps)
            for frame_index, (local_time, frame_duration) in enumerate(schedule):
                frame = work / f"scene-{index:04d}-frame-{frame_index:05d}.png"
                render_scene_png(scene, frame, width=width, height=height,
                                 time_seconds=local_time if animated else 0.0)
                rendered_frames+=1
                escaped = str(frame).replace("\\", "/").replace("'", "'\\''")
                entries.append(f"file '{escaped}'\nduration {_seconds(frame_duration)}\n")
        # Concat demuxer uses the final image once more to honor the last duration.
        entries.append(entries[-1].split("\nduration",1)[0]+"\n")
        concat.write_text("".join(entries),encoding="utf-8")
        command=[ffmpeg,"-y","-f","concat","-safe","0","-i",str(concat),"-i",str(narration)]
        if music:
            command += ["-stream_loop","-1","-i",str(music)]
        if effects:
            command += ["-stream_loop","-1","-i",str(effects)]
        graph,label=build_audio_filter(
            has_music=bool(music),has_effects=bool(effects),duration=duration,
            voice_gain=voice_gain,music_gain=music_gain,effects_gain=effects_gain,
        )
        command += [
            "-filter_complex",graph,"-map","0:v:0","-map",label,
            "-t",_seconds(duration),"-r",str(fps),"-vf","fps="+str(fps),
            "-c:v","libx264","-preset","veryfast","-crf","23","-pix_fmt","yuv420p",
            "-c:a","aac","-b:a","192k","-movflags","+faststart",str(out),
        ]
        completed=subprocess.run(command,capture_output=True,text=True,check=False)
        if completed.returncode:
            raise RuntimeError("FFmpeg export failed: "+completed.stderr[-2500:])
    if not out.is_file() or out.stat().st_size==0:
        raise RuntimeError("FFmpeg did not create a valid output file")
    return {
        "output":str(out),"duration_seconds":round(duration,3),
        "resolution":f"{width}x{height}","fps":fps,"rendered_frames":rendered_frames,"size_bytes":out.stat().st_size,"subtitle":str(subtitle_path),
        "audio_tracks":{"narration":True,"music":bool(music),"effects":bool(effects)},
    }
