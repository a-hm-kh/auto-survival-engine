"""Real MP4 acceptance sample using the same production exporter."""
import json
import subprocess
import sys
import time
import wave
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.production.video_export import assemble_video

def main():
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    audio=out/"silent-test.wav"
    scenes=[
       {"scene_id":"scene-001","setting":"A city street","characters":["Worker Noah"],
        "action":"Noah talks to the camera","camera":"medium",
        "narration":"Today we are visiting the city."},
       {"scene_id":"scene-002","setting":"A city street","characters":[],
        "visual_type":"environment","action":"Cars slowly move in a queue","camera":"wide",
        "narration":"في المدينة يوجد ازدحام مروري خانق"},
       {"scene_id":"scene-003","setting":"A garden park","characters":["Mira"],
        "action":"Mira talks and waves","camera":"wide","composition":"left three-quarter",
        "narration":"The park is a quieter place to relax."},
       {"scene_id":"scene-004","setting":"An office","characters":["Business Jordan glasses"],
        "action":"Jordan works at the desk","camera":"medium","composition":"left three-quarter",
        "narration":"At the office, Jordan works at the desk."},
       {"scene_id":"scene-005","setting":"A garden park","characters":["Mira"],
        "action":"Mira reads a book","camera":"medium","composition":"right three-quarter",
        "narration":"Mira reads a book on the bench."}
    ]
    for scene in scenes:scene["duration_seconds"]=1.5
    expected_frames=round(sum(scene["duration_seconds"] for scene in scenes)*30)
    with wave.open(str(audio),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000)
        f.writeframes(b"\0\0"*round(sum(scene["duration_seconds"] for scene in scenes)*16000))
    start=time.perf_counter()
    result=assemble_video({"style_mode":"brick_world","brick_animation":True,"format":"short","scenes":scenes},
                          audio,out/"brick-motion.mp4",fps=30,render_size=(720,1280))
    assert [p["environment"] for p in result["brick_scene_profiles"]]==["rich"]*5
    assert [p["shot"] for p in result["brick_scene_profiles"]]==["eye_level","aerial","eye_level","eye_level","eye_level"]
    assert [p["crowd"] for p in result["brick_scene_profiles"]]==["auto"]*5
    assert [p["interaction"] for p in result["brick_scene_profiles"]]==["none","none","none","work","read"]
    assert result["brick_scene_profiles"][1]["traffic"]
    result["elapsed_seconds"]=round(time.perf_counter()-start,3)
    probe=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"brick-motion.mp4")],text=True)
    result["probe"]=json.loads(probe)
    video=next(x for x in result["probe"]["streams"] if x["codec_type"]=="video")
    assert (video["width"],video["height"])==(720,1280)
    assert video["avg_frame_rate"]=="30/1"
    assert int(video["nb_frames"])==expected_frames
    assert result["rendered_frames"]==expected_frames==result["submitted_frames"]
    timestamps=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
       "-show_entries","frame=best_effort_timestamp_time","-of","json",str(out/"brick-motion.mp4")],text=True))
    times=[float(x["best_effort_timestamp_time"]) for x in timestamps["frames"]]
    assert len(times)==expected_frames
    assert max(abs(t-i/30.) for i,t in enumerate(times))<.000002
    hashes=subprocess.check_output(["ffmpeg","-v","error","-i",str(out/"brick-motion.mp4"),
                   "-map","0:v:0","-f","framemd5","-"],text=True)
    frames=[row.rsplit(",",1)[-1].strip() for row in hashes.splitlines() if row and not row.startswith("#")]
    assert len(frames)==expected_frames
    distinct=sum(a!=b for a,b in zip(frames,frames[1:]))
    assert distinct>=round(expected_frames*.88), "Too many visually identical adjacent decoded frames"
    result["decoded_frame_count"]=len(frames)
    result["adjacent_changed_frames"]=distinct
    result["max_timestamp_error_seconds"]=max(abs(t-i/30.) for i,t in enumerate(times))
    (out/"motion-report.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    audio.unlink()
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
