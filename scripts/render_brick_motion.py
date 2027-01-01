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
                          audio,out/"brick-motion.mp4",fps=24,render_size=(320,560),brick_motion_fps=8)
    result["elapsed_seconds"]=round(time.perf_counter()-start,3)
    probe=subprocess.check_output(["ffprobe","-v","error","-show_streams","-show_format","-of","json",str(out/"brick-motion.mp4")],text=True)
    result["probe"]=json.loads(probe)
    (out/"motion-report.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    audio.unlink()
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
