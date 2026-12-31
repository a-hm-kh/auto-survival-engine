"""Render the first actual Brick World acceptance pack."""
import argparse
from pathlib import Path
import sys
import time
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.production.raster_renderer import render_scene_png

SCENES={
"01_front":{"characters":["Mira"],"composition":"front view"},
"02_three_quarter":{"characters":["Mira"],"composition":"three-quarter view"},
"03_side":{"characters":["Mira"],"composition":"side view"},
"04_rear":{"characters":["Mira"],"composition":"rear view"},
"05_wave":{"characters":["Alex"],"action":"Alex waves","composition":"three-quarter view"},
"06_point":{"characters":["Worker Noah"],"action":"Noah points","composition":"three-quarter view"},
"07_business":{"characters":["Business Jordan glasses"],"composition":"three-quarter view"},
"08_portrait":{"characters":["Mira"],"camera":"close_up","composition":"three-quarter view"},
"09_group":{"characters":["Mira","Worker Noah","Business Jordan glasses"],"camera":"wide"},
"10_walk":{"characters":["Alex"],"action":"Alex walks"},
"11_brick_parts":{"visual_type":"environment","characters":[]},
"12_night":{"characters":["Worker Noah"],"setting":"night studio","composition":"light from the right"},
"13_group_wide":{"characters":["Mira","Alex","Worker Noah","Business Jordan glasses"],"camera":"wide"},
"14_worker_portrait":{"characters":["Worker Noah"],"camera":"close_up","composition":"three-quarter view"},
"15_cap_front":{"characters":["Worker Noah"],"camera":"close_up","composition":"front view"},
"16_cap_side":{"characters":["Worker Noah"],"camera":"close_up","composition":"side view"},
"17_cap_rear":{"characters":["Worker Noah"],"camera":"medium","composition":"rear view"},
"18_work_uniform":{"characters":["Worker Noah"],"camera":"medium","composition":"front view"},
"19_business_uniform":{"characters":["Business Jordan glasses"],"camera":"medium","composition":"front view"},
"20_casual_uniform":{"characters":["Mira"],"camera":"medium","composition":"front view"},
"21_light_left":{"characters":["Mira"],"camera":"close_up","composition":"front view, light from the left"},
"22_light_right":{"characters":["Mira"],"camera":"close_up","composition":"front view, light from the right"},
"23_sunset_plastic":{"characters":["Worker Noah"],"setting":"sunset studio","composition":"three-quarter view"},
"24_overcast_plastic":{"characters":["Business Jordan glasses"],"setting":"overcast studio","composition":"three-quarter view"},
"25_ground_shadows":{"characters":["Alex"],"action":"Alex waves","composition":"front view, light from the right"},
"26_night_group":{"characters":["Mira","Worker Noah","Business Jordan glasses"],"setting":"night studio","composition":"light from the left"},
}
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--output-dir",type=Path,required=True)
    ap.add_argument("--width",type=int,default=540)
    ap.add_argument("--height",type=int,default=960)
    args=ap.parse_args()
    args.output_dir.mkdir(parents=True,exist_ok=True)
    report={}
    for key,scene in SCENES.items():
        start=time.perf_counter()
        render_scene_png({"style_mode":"brick_world","studio_backdrop":True,**scene},
                         args.output_dir/(key+".png"),width=args.width,height=args.height,time_seconds=.22)
        report[key]=round(time.perf_counter()-start,3)
        print(key,report[key],flush=True)
    (args.output_dir/"render_times.json").write_text(json.dumps(report,indent=2),encoding="utf8")
if __name__=="__main__":main()
