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
"27_world_city":{"characters":["Mira"],"setting":"A modern city street","camera":"wide","studio_backdrop":False},
"28_world_street_dialogue":{"characters":["Mira","Worker Noah"],"setting":"A busy city street","camera":"medium","action":"Mira talks to Noah","studio_backdrop":False},
"29_world_residential":{"characters":["Alex"],"setting":"A residential house","camera":"wide","action":"Alex waves","studio_backdrop":False},
"30_world_office":{"characters":["Business Jordan glasses"],"setting":"An office","camera":"medium","studio_backdrop":False},
"31_world_living_room":{"characters":["Mira","Alex"],"setting":"A living room","camera":"medium","studio_backdrop":False},
"32_world_classroom":{"characters":["Mira"],"setting":"A classroom","camera":"wide","action":"Mira points","studio_backdrop":False},
"33_world_park":{"characters":["Alex","Mira"],"setting":"A garden park","camera":"medium","studio_backdrop":False},
"34_world_night":{"characters":["Worker Noah"],"setting":"A city street at night","camera":"wide","studio_backdrop":False},
"35_world_sunset":{"characters":["Mira"],"setting":"A residential house at sunset","camera":"medium","studio_backdrop":False},
"36_world_empty_city":{"characters":[],"visual_type":"environment","setting":"A city street","camera":"wide","studio_backdrop":False},
"37_world_office_close":{"characters":["Business Jordan glasses"],"setting":"An office","camera":"close_up","studio_backdrop":False},
"39_world_house_detail":{"characters":["Mira","Alex"],"setting":"A residential house","camera":"medium","studio_backdrop":False},
"40_world_city_portrait":{"characters":["Worker Noah"],"setting":"A city street","camera":"medium_close_up","studio_backdrop":False},
"38_world_class_group":{"characters":["Mira","Alex","Worker Noah","Business Jordan glasses"],"setting":"A classroom","camera":"wide","studio_backdrop":False},
"41_rich_city":{"setting":"A modern city street","camera":"wide","characters":["Mira"],"brick_environment":"rich","studio_backdrop":False},
"42_rich_city_dialogue":{"setting":"A busy city street","camera":"medium","characters":["Mira","Worker Noah"],"brick_environment":"rich","studio_backdrop":False},
"43_rich_residential":{"setting":"A residential house","camera":"wide","characters":["Alex"],"brick_environment":"rich","studio_backdrop":False},
"44_rich_office":{"setting":"An office","camera":"medium","characters":["Business Jordan glasses"],"brick_environment":"rich","studio_backdrop":False},
"45_rich_living_room":{"setting":"A living room","camera":"medium","characters":["Mira","Alex"],"brick_environment":"rich","studio_backdrop":False},
"46_rich_classroom":{"setting":"A classroom","camera":"wide","characters":["Mira"],"brick_environment":"rich","studio_backdrop":False},
"47_rich_park":{"setting":"A garden park","camera":"medium","characters":["Alex","Mira"],"brick_environment":"rich","studio_backdrop":False},
"48_rich_city_night":{"setting":"A city street at night","camera":"wide","characters":["Worker Noah"],"brick_environment":"rich","studio_backdrop":False},
"49_rich_park_wide":{"setting":"A garden park","camera":"wide","characters":[],"brick_environment":"rich","studio_backdrop":False,"visual_type":"environment"},
"50_rich_office_close":{"setting":"An office","camera":"close_up","characters":["Business Jordan glasses"],"brick_environment":"rich","studio_backdrop":False},
"51_depth_city":{"characters":["Mira"],"setting":"A city street","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"52_depth_park":{"characters":[],"visual_type":"environment","setting":"A garden park","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"53_depth_house":{"characters":["Alex"],"setting":"A residential house at sunset","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"54_color_city_night":{"characters":["Mira","Worker Noah"],"setting":"A city street at night","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"55_color_park_night":{"characters":["Alex"],"setting":"A garden park at night","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"56_color_house_night":{"characters":["Mira"],"setting":"A residential house at night","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"57_color_park_day":{"characters":[],"visual_type":"environment","setting":"A garden park","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"58_eye_city_dialogue":{"style_mode":"brick_world","scene_id":"scene-001","characters":["Worker Noah"],"setting":"A city street","camera":"medium","action":"Noah talks to the camera","brick_environment":"rich","studio_backdrop":False},
"59_aerial_traffic":{"style_mode":"brick_world","characters":[],"visual_type":"environment","setting":"A city street","narration":"في المدينة يوجد ازدحام مروري خانق","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"60_eye_park_wide":{"style_mode":"brick_world","characters":["Mira"],"setting":"A garden park","camera":"wide","composition":"left three-quarter","brick_environment":"rich","studio_backdrop":False},
"61_eye_office_close":{"style_mode":"brick_world","characters":["Business Jordan glasses"],"setting":"An office","camera":"close_up","composition":"front view","brick_environment":"rich","studio_backdrop":False},
"62_metric_city_wide":{"characters":["Mira"],"setting":"A city street","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"63_metric_city_aerial":{"characters":[],"visual_type":"environment","setting":"A city street","narration":"There is heavy traffic in the city","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"64_metric_residential":{"characters":["Alex"],"setting":"A residential house","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"65_metric_park":{"characters":["Mira","Alex"],"setting":"A garden park","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"66_aerial_neighborhood":{"characters":[],"visual_type":"environment","setting":"A city street","narration":"The entire city is growing","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"67_aerial_neighborhood_night":{"characters":[],"visual_type":"environment","setting":"A city street at night","narration":"There is heavy traffic in the city","camera":"wide","brick_environment":"rich","studio_backdrop":False},
"68_crowd_city":{"setting":"A city street","camera":"wide","characters":["Mira"],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"69_crowd_park":{"setting":"A garden park","camera":"wide","characters":["Mira","Alex"],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"70_crowd_office":{"setting":"An office","camera":"wide","characters":["Business Jordan glasses"],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"71_crowd_school":{"setting":"A classroom","camera":"wide","characters":["Mira"],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"72_crowd_house":{"setting":"A residential house","camera":"wide","characters":["Alex"],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"73_crowd_city_night":{"setting":"A city street at night","camera":"wide","characters":["Worker Noah"],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"74_crowd_aerial":{"setting":"A city street","camera":"wide","characters":[],"brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False,"visual_type":"environment","narration":"There is heavy traffic in the city"},
"75_crowd_street_motion_start":{"characters":[],"visual_type":"environment","setting":"A city street","camera":"wide","brick_environment":"rich","brick_crowd":"busy","brick_animation":True,"duration_seconds":2.0,"sample_time":0.0,"studio_backdrop":False},
"76_crowd_street_motion_end":{"characters":[],"visual_type":"environment","setting":"A city street","camera":"wide","brick_environment":"rich","brick_crowd":"busy","brick_animation":True,"duration_seconds":2.0,"sample_time":1.8,"studio_backdrop":False},
"77_crowd_visible_city":{"characters":["Mira"],"setting":"A city street","camera":"wide","composition":"front view","brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"78_crowd_visible_park":{"characters":["Alex"],"setting":"A garden park","camera":"wide","composition":"front view","brick_environment":"rich","brick_crowd":"busy","studio_backdrop":False},
"79_interaction_park_bench":{"characters":["Alex"],"setting":"A garden park","camera":"medium","composition":"left three-quarter","brick_environment":"rich","brick_interaction":"sit","brick_crowd":"auto","studio_backdrop":False},
"80_interaction_sofa_read":{"characters":["Mira"],"setting":"A living room","camera":"medium","composition":"left three-quarter","brick_environment":"rich","brick_interaction":"read","brick_crowd":"auto","studio_backdrop":False},
"81_interaction_office_work":{"characters":["Business Jordan glasses"],"setting":"An office","camera":"medium","composition":"left three-quarter","brick_environment":"rich","brick_interaction":"work","brick_crowd":"auto","studio_backdrop":False},
"82_interaction_classroom_seat":{"characters":["Mira"],"setting":"A classroom","camera":"medium","composition":"left three-quarter","brick_environment":"rich","brick_interaction":"sit","brick_crowd":"auto","studio_backdrop":False},
"83_interaction_street_phone":{"characters":["Worker Noah"],"setting":"A city street","camera":"medium","composition":"left three-quarter","brick_environment":"rich","brick_interaction":"phone","brick_crowd":"auto","studio_backdrop":False},
"84_interaction_house_bench":{"characters":["Alex"],"setting":"A residential house","camera":"medium","composition":"left three-quarter","brick_environment":"rich","brick_interaction":"sit","brick_crowd":"auto","studio_backdrop":False},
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
                         args.output_dir/(key+".png"),width=args.width,height=args.height,time_seconds=float(scene.get("sample_time",.22)))
        report[key]=round(time.perf_counter()-start,3)
        print(key,report[key],flush=True)
    (args.output_dir/"render_times.json").write_text(json.dumps(report,indent=2),encoding="utf8")
if __name__=="__main__":main()
