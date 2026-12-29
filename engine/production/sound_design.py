"""Generate a small, deterministic procedural sound-effects bed from scene cues."""
from __future__ import annotations

from array import array
import math
import random
import sys
import wave
from pathlib import Path
from typing import Any


def _sample(cue: str, position: float, duration: float, rng: random.Random) -> float:
    progress=max(0.0,min(1.0,position/duration))
    if cue=="soft_whoosh":
        envelope=math.sin(math.pi*progress)**1.4
        noise=rng.uniform(-1.0,1.0)
        low=math.sin(2*math.pi*(120+180*progress)*position)
        return (0.55*noise+0.25*low)*envelope*0.28
    if cue=="mechanical_impact":
        envelope=math.exp(-7.0*progress)
        return (math.sin(2*math.pi*85*position)+0.35*math.sin(2*math.pi*210*position))*envelope*0.42
    if cue=="cinematic_impact":
        envelope=math.exp(-5.5*progress)
        return (math.sin(2*math.pi*58*position)+0.2*math.sin(2*math.pi*116*position))*envelope*0.55
    return 0.0


def generate_effects_track(
    blueprint: dict[str, Any],
    output: str | Path,
    *,
    sample_rate: int = 22050,
    seed: int = 7,
) -> dict[str, Any]:
    """Place brief generated cues at scene boundaries and write a WAV bed."""
    if sample_rate < 8000 or sample_rate > 48000:
        raise ValueError("sample_rate must be between 8000 and 48000")
    scenes=blueprint.get("scenes",[])
    if not scenes:
        raise ValueError("Blueprint has no scenes")
    duration=sum(float(scene["duration_seconds"]) for scene in scenes)
    if duration<=0:
        raise ValueError("Blueprint duration must be positive")
    total_frames=int(math.ceil(duration*sample_rate))
    track=array('f',[0.0])*total_frames
    rng=random.Random(seed)
    cursor=0.0
    cue_count=0
    cue_duration=0.72
    for scene in scenes:
        for cue in scene.get("sound_cues",[]):
            if cue not in {"soft_whoosh","mechanical_impact","cinematic_impact"}:
                continue
            cue_count+=1
            start=int(cursor*sample_rate)
            count=min(int(cue_duration*sample_rate),total_frames-start)
            for offset in range(max(0,count)):
                t=offset/sample_rate
                track[start+offset]+=_sample(cue,t,cue_duration,rng)
        cursor+=float(scene["duration_seconds"])
    peak=max((abs(value) for value in track),default=0.0)
    if peak>0:
        gain=min(0.82,0.82/peak)
        for index,value in enumerate(track):
            track[index]=max(-0.95,min(0.95,value*gain))
    path=Path(output)
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),"wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(sample_rate)
        pcm=array('h',(int(value*32767) for value in track))
        if sys.byteorder != "little":
            pcm.byteswap()
        stream.writeframes(pcm.tobytes())
    return {"path":str(path),"duration_seconds":round(total_frames/sample_rate,3),
            "cue_count":cue_count,"sample_rate":sample_rate}


