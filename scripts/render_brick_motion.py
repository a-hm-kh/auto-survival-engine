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
       {"setting":"A city street","characters":["Worker Noah"],"action":"Noah walks",
        "brick_traffic":True,"camera":"wide"},
       {"setting":"An office","characters":["Business Jordan glasses"],"action":"Jordan carries a briefcase",
        "brick_prop":"briefcase","brick_camera_motion":"push_in","camera":"medium"},
       {"setting":"A garden park","characters":["Mira"],"action":"Mira waves",
        "camera":"medium","brick_camera_motion":"locked"}
    ]
    for i,s in enumerate(scenes):s.update(duration_seconds=1.5,narration=f"Motion demonstration {i+1}")
    with wave.open(str(audio),"wb") as f:
        f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000)
        f.writeframes(b"\0\0"*72000)
    start=time.perf_counter()
    result=assemble_video({"style_mode":"brick_world","brick_animation":True,"format":"short","scenes":scenes},
                          audio,out/"brick-motion.mp4",fps=30,render_size=(720,1280))
    result["elapsed_seconds"]=round(time.perf_counter()-start,3)
    probe=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"brick-motion.mp4")],text=True)
    result["probe"]=json.loads(probe)
    video=next(x for x in result["probe"]["streams"] if x["codec_type"]=="video")
    assert (video["width"],video["height"])==(720,1280)
    assert video["avg_frame_rate"]=="30/1"
    assert int(video["nb_frames"])==135
    assert result["rendered_frames"]==135==result["submitted_frames"]
    timestamps=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
       "-show_entries","frame=best_effort_timestamp_time","-of","json",str(out/"brick-motion.mp4")],text=True))
    times=[float(x["best_effort_timestamp_time"]) for x in timestamps["frames"]]
    assert len(times)==135
    assert max(abs(t-i/30.) for i,t in enumerate(times))<.000002
    hashes=subprocess.check_output(["ffmpeg","-v","error","-i",str(out/"brick-motion.mp4"),
                   "-map","0:v:0","-f","framemd5","-"],text=True)
    frames=[row.rsplit(",",1)[-1].strip() for row in hashes.splitlines() if row and not row.startswith("#")]
    assert len(frames)==135
    distinct=sum(a!=b for a,b in zip(frames,frames[1:]))
    assert distinct>=120, "Too many visually identical adjacent decoded frames"
    result["decoded_frame_count"]=len(frames)
    result["adjacent_changed_frames"]=distinct
    result["max_timestamp_error_seconds"]=max(abs(t-i/30.) for i,t in enumerate(times))
    (out/"motion-report.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    audio.unlink()
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
