"""Generate a small visual acceptance pack for the local cartoon renderer.

Run with: python scripts/render_cartoon_showcase.py --output-dir cartoon-showcase
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

# Running this file directly puts scripts/ on sys.path, not the repository root.
# Add the project root so the engine package is importable in CI and local runs.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.production.raster_renderer import render_scene_png


SCENES = {
    "01_single_character_park": {
        "visual_type": "illustration",
        "setting": "A sunny park with rolling green hills.",
        "visual_intent": "A young traveler greets the viewer on a park path.",
        "action": "The traveler waves hello with a cheerful expression.",
        "motion": "The traveler raises one hand and waves to a passing friend.",
        "characters": ["Alex"],
        "camera": "medium",
        "composition": "character centered",
    },
    "02_two_characters_room": {
        "visual_type": "illustration",
        "setting": "A warm living room with a large window.",
        "visual_intent": "Two friends discuss a surprising discovery beside a table.",
        "action": "Mira points to the open book and explains the discovery.",
        "motion": "Mira leans toward the book and gestures while Noah listens.",
        "characters": ["Mira", "Noah"],
        "props": ["table", "book"],
        "camera": "medium",
        "composition": "two characters facing each other",
        "on_screen_text": "A surprising discovery",
    },
    "03_close_up_reaction": {
        "visual_type": "illustration",
        "setting": "A quiet office with a window.",
        "visual_intent": "A close view of a worker reacting to unexpected news.",
        "action": "The worker looks surprised after reading a message.",
        "motion": "The worker raises their eyebrows and opens their mouth in shock.",
        "characters": ["Jordan"],
        "props": ["phone"],
        "camera": "close_up",
        "composition": "character on the right",
    },
    "04_city_environment": {
        "visual_type": "environment",
        "setting": "A modern city street with tall buildings.",
        "visual_intent": "A clean establishing view of a city street in daylight.",
        "action": "A pedestrian walks along the street.",
        "motion": "The pedestrian moves forward along the pavement.",
        "characters": ["Pedestrian"],
        "camera": "wide",
        "composition": "character on the left",
    },
    "05_three_characters_workshop": {
        "setting": "A workshop room with a large window.",
        "characters": ["Mira", "Noah", "Jordan"],
        "action": "Mira points to the box while the others listen.",
        "props": ["table", "box", "laptop", "book"],
        "camera": "medium", "composition": "group facing each other",
    },
    "06_close_up_emotion": {
        "setting": "A sunny park.", "characters": ["Alex"],
        "action": "Alex is sad and regrets the decision.",
        "camera": "close_up", "composition": "character centered",
    },
    "08_walk_phase_a": {
        "visual_type": "environment", "setting": "A city street.",
        "characters": ["Pedestrian"], "action": "Pedestrian walks along the pavement.",
        "camera": "medium", "composition": "character on the left", "sample_time": 0.0,
    },
    "09_walk_phase_b": {
        "visual_type": "environment", "setting": "A city street.",
        "characters": ["Pedestrian"], "action": "Pedestrian walks along the pavement.",
        "camera": "medium", "composition": "character on the left", "sample_time": .4,
    },
    "10_second_actor_speaks": {
        "setting": "A quiet office.", "characters": ["Mira","Noah"],
        "action": "Noah talks to Mira and smiles.", "camera": "medium",
        "composition": "two characters facing each other", "sample_time": .22,
    },
    "11_worried_character": {
        "setting": "A quiet office.", "characters": ["Jordan"],
        "action": "Jordan thinks about the news and looks worried.",
        "camera": "close_up", "composition": "character centered",
    },
    "12_high_angle": {
        "setting":"A sunny park.", "characters":["Mira","Noah"],
        "action":"Mira talks to Noah.", "camera":"high_angle",
        "composition":"two characters facing each other", "sample_time":.22,
    },
    "13_low_angle": {
        "visual_type":"environment", "setting":"A modern city street.",
        "characters":["Alex"], "action":"Alex points toward the skyline.",
        "camera":"low_angle", "composition":"character centered",
    },
    "14_six_character_ensemble": {
        "setting":"A warm living room.", "characters":["Alex","Mira","Noah","Jordan","Taylor","Kim"],
        "action":"Taylor talks to the group and smiles.", "camera":"medium",
        "composition":"group centered", "sample_time":.22,
    },
    "15_coastal_establishing": {
        "visual_type":"environment","setting":"A sunny coastal beach.",
        "visual_intent":"A calm sea and sandy shore.","characters":[],"camera":"wide",
    },
    "16_night_city": {
        "visual_type":"environment","setting":"A city street at night.",
        "characters":["Noah"],"action":"Noah walks along the street.","camera":"wide",
        "composition":"character on the left","sample_time":.4,
    },
    "17_castle_establishing": {
        "visual_type":"environment","setting":"A historic castle on a hill.",
        "visual_intent":"An old stone castle with crenellated towers.","characters":[],
        "camera":"wide","suggested_assets":["castle"],
    },
    "18_mountain_forest": {
        "visual_type":"environment","setting":"A mountain forest at sunset.",
        "characters":["Taylor"],"action":"Taylor points toward the mountains.",
        "camera":"wide","composition":"character on the left",
    },
    "19_evening_close_up": {
        "visual_type":"environment","setting":"A city street at night.",
        "characters":["Ava"],"action":"Ava smiles.","camera":"close_up",
        "composition":"character centered",
    },
    "20_daylight_close_up": {
        "visual_type":"environment","setting":"A city street in daylight.",
        "characters":["Ava"],"action":"Ava smiles.","camera":"close_up",
        "composition":"character centered",
    },
    "21_medium_phone": {
        "setting":"A quiet office.","characters":["Sam"],"props":["phone"],
        "action":"Sam reads a message and looks worried.","camera":"medium",
        "composition":"character centered",
    },
    "22_long_caption": {
        "setting":"A warm living room.","characters":["Jordan"],
        "action":"Jordan explains the unexpected discovery.","camera":"medium",
        "on_screen_text":"An unexpected discovery changes the entire course of the story",
        "sample_time":.22,
    },
    "23_right_pavement": {
        "visual_type":"environment","setting":"A sunny city street.",
        "characters":["Noah"],"action":"Noah walks along the right pavement.",
        "camera":"wide","composition":"character on the right","sample_time":.4,
    },
    "24_face_detail": {
        "setting":"A bright studio room.","characters":["Ava"],"camera":"close_up",
        "action":"Ava smiles with delight.","composition":"character centered",
    },
    "25_hand_and_sleeve_detail": {
        "setting":"A bright studio room.","characters":["Sam"],"camera":"close_up",
        "action":"Sam waves hello.","sample_time":.22,
    },
    "26_clothing_and_hair_cast": {
        "setting":"A quiet studio room.","characters":["Ava","Jordan","Taylor"],
        "action":"Taylor talks to Ava.","camera":"medium","sample_time":.22,
    },
    "27_angry_close_up": {
        "setting":"A quiet office.","characters":["Ava"],"camera":"close_up",
        "action":"Ava is angry about the surprising news.",
    },
    "28_laughing_close_up": {
        "setting":"A bright studio room.","characters":["Ava"],"camera":"close_up",
        "action":"Ava laughs with delight.","motion":"Ava laughs.",
    },
    "29_modern_architecture": {
        "visual_type":"environment","setting":"A modern downtown city street.",
        "visual_intent":"Modern architecture, glass offices and stone storefronts.",
        "characters":[],"camera":"wide",
    },
    "30_historic_old_town": {
        "visual_type":"environment","setting":"A historic old town street in daylight.",
        "characters":["Mira"],"action":"Mira walks through the old town.","camera":"wide",
        "composition":"character on the left","sample_time":.2,
    },
    "31_residential_village": {
        "visual_type":"environment","setting":"A residential village at sunset.",
        "characters":[],"camera":"wide",
    },
    "32_industrial_warehouse": {
        "visual_type":"environment","setting":"An industrial warehouse district.",
        "characters":[],"camera":"wide",
    },
    "33_bedroom_interior": {
        "visual_type":"environment","setting":"A cozy bedroom in daylight.",
        "characters":[],"camera":"wide",
    },
    "34_kitchen_interior": {
        "visual_type":"environment","setting":"A modern kitchen.",
        "characters":["Ava"],"action":"Ava talks about a recipe.","camera":"medium",
        "composition":"character on the left","sample_time":.22,
    },
    "35_night_living_room": {
        "visual_type":"environment","setting":"A quiet living room at night.",
        "characters":[],"camera":"wide",
    },
    "36_winter_mountain_forest": {
        "visual_type":"environment","setting":"A snowy winter mountain forest.",
        "characters":["Taylor"],"action":"Taylor walks along the trail.","camera":"wide",
        "composition":"character on the left","sample_time":.2,
    },
    "37_desert_landscape": {
        "visual_type":"environment","setting":"A desert of sandy dunes at sunset.",
        "characters":[],"camera":"wide",
    },
    "38_autumn_garden": {
        "visual_type":"environment","setting":"An autumn garden with a winding path.",
        "characters":["Mira"],"action":"Mira walks along the path.","camera":"wide",
        "sample_time":.4,
    },
    "39_eiffel_lattice": {
        "visual_type":"environment","setting":"A historic town plaza in daylight.",
        "visual_intent":"The Eiffel Tower.","suggested_assets":["eiffel_tower"],
        "characters":[],"camera":"wide",
    },
    "40_harbor_sailing_ship": {
        "visual_type":"environment","setting":"A coastal harbor at sunset.",
        "visual_intent":"A wooden sailing ship beside the quay.","suggested_assets":["ship"],
        "characters":[],"camera":"wide",
    },
    "41_lighthouse_coast": {
        "visual_type":"environment","setting":"A coastal beach at night.",
        "visual_intent":"A lighthouse by the shore and a distant boat.",
        "characters":[],"camera":"wide",
    },
    "42_stone_bridge": {
        "visual_type":"environment","setting":"A coastal harbor.",
        "visual_intent":"A stone bridge crossing the harbor.","characters":[],"camera":"wide",
    },
    "43_workshop_objects": {
        "setting":"A workshop room in daylight.","characters":["Jordan","Mira"],
        "action":"Jordan points at the box.","camera":"medium",
        "props":["table","box","book","laptop","cup"],
    },
    "44_grounded_chair_and_bag": {
        "visual_type":"environment","setting":"A quiet office.",
        "characters":[],"camera":"wide","props":["chair","bag"],
    },
    "45_rainy_city_street": {
        "visual_type":"environment","setting":"A rainy modern city street.",
        "characters":["Noah"],"action":"Noah walks along the pavement.","camera":"wide",
        "composition":"character on the left","sample_time":.4,
    },
    "46_night_desk_objects": {
        "visual_type":"environment","setting":"A quiet office at night.",
        "characters":[],"camera":"wide","props":["table","book","lamp","bottle","cup"],
    },
    "47_proportion_full_body": {
        "setting":"A bright studio room.","characters":["Ava"],"camera":"medium",
        "action":"Ava stands calmly.","composition":"character centered",
    },
    "48_body_build_cast": {
        "setting":"A bright studio room.","characters":["Alex","Mira","Jordan"],
        "camera":"medium","action":"Alex stands beside Mira and Jordan.",
    },
    "49_stature_comparison": {
        "setting":"A quiet office.","characters":["Alex","Ava","Mira"],
        "camera":"medium","action":"Ava talks to Alex and Mira.",
    },
    "50_anatomical_walk": {
        "visual_type":"environment","setting":"A sunny city street.","characters":["Alex"],
        "action":"Alex walks on the pavement.","camera":"medium","composition":"character on the left",
        "sample_time":.18,
    },
    "51_perspective_cast": {
        "setting":"A historic town plaza in daylight.","characters":["Alex","Mira","Noah"],
        "action":"Mira talks to Alex and Noah.","camera":"medium",
        "composition":"foreground and background","sample_time":.22,
    },
    "52_cinematic_close_portrait": {
        "setting":"A quiet office at sunset.","characters":["Ava"],"camera":"close_up",
        "action":"Ava looks worried.","composition":"character centered",
    },
    "53_medium_close_conversation": {
        "setting":"A quiet cafe room.","characters":["Jordan"],"camera":"medium_close_up",
        "action":"Jordan explains the news.","sample_time":.2,
    },
    "54_extreme_close_emotion": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"extreme_close_up",
        "action":"Mira smiles after discovering a secret.",
    },
    "55_street_perspective": {
        "visual_type":"environment","setting":"A modern downtown city street in daylight.",
        "characters":["Noah"],"action":"Noah walks along the pavement.","camera":"wide",
        "composition":"character on the left","sample_time":.3,
    },
    "56_low_angle_architecture": {
        "visual_type":"environment","setting":"A historic town plaza.","characters":["Mira"],
        "action":"Mira looks up.","camera":"low_angle",
    },
    "57_shallow_focus_room": {
        "setting":"A workshop room in daylight.","characters":["Jordan"],"action":"Jordan looks worried.",
        "camera":"close_up","composition":"shallow focus",
    },
    "58_deep_focus_room": {
        "setting":"A workshop room in daylight.","characters":["Jordan"],"action":"Jordan looks worried.",
        "camera":"close_up","composition":"deep focus",
    },
    "59_sunset_directional_shadow": {
        "setting":"An autumn park at sunset.","characters":["Ava"],"action":"Ava stands calmly.",
        "camera":"medium","composition":"light from the right",
    },
    "60_window_key_light": {
        "setting":"A warm living room in daylight.","characters":["Mira","Noah"],
        "action":"Mira talks to Noah.","camera":"medium","composition":"light from the left","sample_time":.2,
    },
    "61_foreground_forest_framing": {
        "setting":"A mountain forest at sunset.","characters":["Alex"],
        "action":"Alex watches the mountains.","camera":"wide",
        "composition":"foreground framing character centered",
    },
    "62_foreground_room_framing": {
        "setting":"A quiet office at night.","characters":["Ava"],"action":"Ava waits calmly.",
        "camera":"wide","composition":"foreground framing character centered",
    },
    "63_A1_shoulders_and_chest": {
        "setting":"A bright studio room.","characters":["Ava","Alex","Jordan"],
        "camera":"medium","action":"Ava stands beside Alex and Jordan.",
    },
    "64_A2_shoulder_socket_wave": {
        "setting":"A bright studio room.","characters":["Jordan"],"camera":"medium_close_up",
        "action":"Jordan waves hello.","sample_time":.15,
    },
    "65_A3_bent_elbows": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"medium_close_up",
        "action":"Mira talks about a plan.","sample_time":.24,
    },
    "66_A4_phone_wrist": {
        "setting":"A quiet office.","characters":["Sam"],"camera":"close_up",
        "action":"Sam reads a message on the phone.","props":["phone"],
    },
    "67_A5_pointing_hand": {
        "setting":"A bright studio room.","characters":["Ava"],"camera":"medium",
        "action":"Ava points at a sign.",
    },
    "68_A6_tailored_wardrobe": {
        "setting":"A bright studio room.","characters":["Noah","Sam","Taylor"],
        "camera":"medium","action":"Noah stands with Sam and Taylor.",
    },
    "69_A7_walk_legs": {
        "setting":"A quiet studio room.","characters":["Mira"],"camera":"medium",
        "action":"Mira walks slowly.","sample_time":.16,
    },
    "70_A8_weight_transfer": {
        "setting":"A quiet studio room.","characters":["Alex"],"camera":"medium",
        "action":"Alex walks calmly.","sample_time":.4,
    },
    "71_B1_oval_head": {
        "setting":"A bright studio room.","characters":["Ava"],"camera":"extreme_close_up",
        "action":"Ava waits calmly.",
    },
    "72_B2_eyes_and_nose": {
        "setting":"A bright studio room.","characters":["Jordan"],"camera":"extreme_close_up",
        "action":"Jordan looks surprised.",
    },
    "73_B3_smile": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"extreme_close_up",
        "action":"Mira smiles happily.",
    },
    "74_B3_speech": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"close_up",
        "action":"Mira talks about the discovery.","sample_time":.11,
    },
    "75_B4_hair_texture": {
        "setting":"A bright studio room.","characters":["Jordan"],"camera":"extreme_close_up",
        "action":"Jordan smiles.",
    },
    "76_B5_identity_Ava": {
        "setting":"A quiet studio room.","characters":["Ava"],"camera":"extreme_close_up",
        "action":"Ava thinks about the plan.",
    },
    "77_B5_identity_Sam": {
        "setting":"A quiet studio room.","characters":["Sam"],"camera":"extreme_close_up",
        "action":"Sam thinks about the plan.",
    },
    "78_B5_identity_Noah": {
        "setting":"A quiet studio room.","characters":["Noah"],"camera":"extreme_close_up",
        "action":"Noah thinks about the plan.",
    },
    "79_C1_city_human_scale": {
        "setting":"A modern city street with tall buildings.","characters":["Ava"],
        "camera":"wide","composition":"character on the left","action":"Ava walks along the pavement.",
    },
    "80_C1_residential_human_scale": {
        "setting":"A residential neighborhood street.","characters":["Alex"],
        "camera":"medium","composition":"character on the right","action":"Alex stands beside the houses.",
    },
    "81_C2_pavement_road": {
        "setting":"A sunny modern city street.","characters":["Noah"],
        "camera":"wide","composition":"character on the left","action":"Noah walks on the pavement.",
    },
    "82_C2_pedestrian_plaza": {
        "setting":"A historic town square city plaza.","characters":["Mira","Alex"],
        "camera":"wide","composition":"group centered","action":"Mira talks to Alex.",
    },
    "83_C3_street_depth": {
        "setting":"A historic old town street.","characters":["Alex"],
        "camera":"wide","composition":"character on the left, deep focus","action":"Alex walks along the street.",
    },
    "84_C3_different_distances": {
        "setting":"A modern city pedestrian plaza.","characters":["Ava","Mira","Noah"],
        "camera":"wide","composition":"foreground and background, deep focus","action":"Mira talks to Ava.",
    },
    "85_C4_door_and_windows": {
        "setting":"A residential neighborhood city street.","characters":["Sam"],
        "camera":"wide","composition":"character on the right","action":"Sam stands near the building entrance.",
    },
    "86_C4_room_door": {
        "setting":"A bright living room.","characters":["Mira"],
        "camera":"medium","composition":"character on the left","action":"Mira stands near the doorway.",
    },
    "87_C_open_street_corrected": {
        "setting":"A modern city street with tall buildings.","characters":["Ava"],
        "camera":"wide","composition":"character on the left, deep focus","action":"Ava walks along the pavement.",
    },
    "88_C_open_plaza_corrected": {
        "setting":"A historic old town city plaza.","characters":["Alex","Mira"],
        "camera":"wide","composition":"group centered, deep focus","action":"Mira talks with Alex.",
    },
    "89_C_table_scale_corrected": {
        "setting":"A quiet office.","characters":["Noah","Sam"],
        "camera":"medium","action":"Noah points at the book.","props":["table","book"],
    },
    "90_D1_light_from_left": {
        "setting":"A studio room at sunset.","characters":["Ava"],"camera":"close_up",
        "composition":"light from the left","action":"Ava smiles.",
    },
    "91_D1_light_from_right": {
        "setting":"A studio room at sunset.","characters":["Ava"],"camera":"close_up",
        "composition":"light from the right","action":"Ava smiles.",
    },
    "92_D2_walking_phase_a": {
        "setting":"A sunny residential neighborhood city street.","characters":["Noah"],
        "camera":"wide","composition":"character on the left","action":"Noah walks along the pavement.","sample_time":0.0,
    },
    "93_D2_walking_phase_b": {
        "setting":"A sunny residential neighborhood city street.","characters":["Noah"],
        "camera":"wide","composition":"character on the left","action":"Noah walks along the pavement.","sample_time":0.4,
    },
    "94_D3_close_up": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"close_up",
        "action":"Mira smiles happily.","composition":"character centered",
    },
    "95_D3_extreme_close_up": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"extreme_close_up",
        "action":"Mira smiles happily.","composition":"character centered",
    },
    "96_V01_volume_portrait": {
        "setting":"A bright studio room.","characters":["Mira"],"camera":"close_up",
        "composition":"light from the left","action":"Mira smiles happily.",
    },
    "97_V02_bent_arm_volume": {
        "setting":"A bright studio room.","characters":["Ava"],"camera":"medium_close_up",
        "action":"Ava waves hello.","sample_time":.24,"composition":"light from the left",
    },
    "98_V03_facial_planes": {
        "setting":"A warm studio room.","characters":["Jordan"],"camera":"extreme_close_up",
        "action":"Jordan looks surprised.","composition":"light from the right",
    },
    "99_V04_long_hair": {
        "setting":"A studio room at sunset.","characters":["Ava"],"camera":"close_up",
        "composition":"light from the left","action":"Ava smiles.",
    },
    "100_V05_fabric_and_shoes": {
        "setting":"A bright studio room.","characters":["Noah","Sam","Taylor"],
        "camera":"medium","composition":"light from the right","action":"Noah stands with Sam and Taylor.",
    },
    "101_V06_three_quarter_view": {
        "setting":"A quiet office at sunset.","characters":["Mira"],"camera":"close_up",
        "composition":"three-quarter view, character on the left, light from the left",
        "action":"Mira smiles happily.",
    },
    "102_V07_city_materials": {
        "setting":"A modern city street with tall buildings at sunset.","characters":["Ava"],
        "camera":"wide","composition":"character on the left, deep focus","action":"Ava walks along the pavement.",
    },
    "103_V07_room_materials": {
        "setting":"A warm living room.","characters":["Noah"],"camera":"medium",
        "composition":"light from the left","action":"Noah waits calmly.",
    },
    "104_V08_park_depth": {
        "setting":"A sunny autumn park with trees and a trail.","characters":["Alex"],
        "camera":"wide","composition":"character centered, deep focus","action":"Alex greets a friend.",
    },
    "105_V08_forest_depth": {
        "setting":"A mountain forest at sunset.","characters":["Taylor"],"camera":"wide",
        "composition":"foreground framing, deep focus","action":"Taylor points toward the mountain.",
    },
    "106_V09_contact_shadows": {
        "setting":"A warm living room at sunset.","characters":["Mira","Noah"],
        "camera":"medium","composition":"light from the right","action":"Mira talks to Noah.","sample_time":.22,
    },
    "107_V09_city_shadows": {
        "setting":"A sunny residential city street at sunset.","characters":["Alex"],
        "camera":"wide","composition":"character on the left, light from the right","action":"Alex walks along the pavement.","sample_time":.4,
    },
    "108_V10_final_portrait": {
        "setting":"A warm studio room at sunset.","characters":["Mira"],"camera":"extreme_close_up",
        "composition":"three-quarter view, light from the left","action":"Mira smiles happily.",
    },
    "109_V10_final_cinematic": {
        "setting":"A historic old town city plaza at sunset.","characters":["Ava","Alex"],
        "camera":"medium","composition":"foreground and background, deep focus, light from the left",
        "action":"Ava talks to Alex.","sample_time":.2,
    },
    "110_A_style_legacy_full_body": {"setting":"A bright studio room.","characters":["Mira"],"camera":"medium","action":"Mira smiles happily.","style_mode":"legacy_2_5d","studio_backdrop":False,"composition":"character centered","sample_time":0.2},
    "111_A_style_new_full_body": {"setting":"A bright studio room.","characters":["Mira"],"camera":"medium","action":"Mira smiles happily.","style_mode":"stylized_3d_cartoon","studio_backdrop":False,"composition":"character centered","sample_time":0.2},
    "112_A_style_legacy_portrait": {"setting":"A bright studio room.","characters":["Jordan"],"camera":"close_up","action":"Jordan smiles happily.","style_mode":"legacy_2_5d","studio_backdrop":False,"composition":"character centered","sample_time":0.2},
    "113_A_style_new_portrait": {"setting":"A bright studio room.","characters":["Jordan"],"camera":"close_up","action":"Jordan smiles happily.","style_mode":"stylized_3d_cartoon","studio_backdrop":False,"composition":"character centered","sample_time":0.2},
    "114_A_style_studio_wave": {"setting":"A bright studio room.","characters":["Alex"],"camera":"medium","action":"Alex waves hello.","style_mode":"stylized_3d_cartoon","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.2},
    "115_A_style_studio_portrait": {"setting":"A bright studio room.","characters":["Ava"],"camera":"close_up","action":"Ava smiles happily.","style_mode":"stylized_3d_cartoon","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.2},
    "116_A_style_studio_group": {"setting":"A bright studio room.","characters":["Ava","Alex","Mira","Jordan","Noah","Sam"],"camera":"wide","action":"Mira talks with Alex.","style_mode":"stylized_3d_cartoon","studio_backdrop":True,"composition":"group centered","sample_time":0.2},
    "117_A_style_city": {"setting":"A residential city street.","characters":["Noah"],"camera":"wide","action":"Noah walks along the pavement.","style_mode":"stylized_3d_cartoon","studio_backdrop":False,"composition":"character on the left","sample_time":0.2},
    "118_A_style_studio_walk": {"setting":"A bright studio room.","characters":["Sam"],"camera":"medium","action":"Sam walks calmly.","style_mode":"stylized_3d_cartoon","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.2},
    "119_A_style_custom_eyes": {"setting":"A bright studio room.","characters":["Jordan"],"camera":"close_up","action":"Jordan smiles happily.","style_mode":"stylized_3d_cartoon","studio_backdrop":True,"composition":"character centered","sample_time":0.2,"style_controls":{"eye_scale":1.4,"face_roundness":1,"material_softness":1.5}},
    "120_AR_front_body": {"setting":"A bright studio room.","characters":["Mira"],"camera":"medium","action":"Mira smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"front view","sample_time":0.18},
    "121_AR_three_quarter_body": {"setting":"A bright studio room.","characters":["Mira"],"camera":"medium","action":"Mira smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.18},
    "122_AR_male_wave": {"setting":"A bright studio room.","characters":["Alex"],"camera":"medium","action":"Alex waves hello.","style_mode":"character_v2","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.18},
    "123_AR_business": {"setting":"A bright studio room.","characters":["Business Alex"],"camera":"medium","action":"Business Alex smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.18},
    "124_AR_student": {"setting":"A bright studio room.","characters":["Student Sam"],"camera":"medium","action":"Student Sam smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.18},
    "125_AR_portrait": {"setting":"A bright studio room.","characters":["Ava"],"camera":"close_up","action":"Ava smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.18},
    "126_AR_profile": {"setting":"A bright studio room.","characters":["Mira"],"camera":"medium","action":"Mira smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"profile view","sample_time":0.18},
    "127_AR_rear": {"setting":"A bright studio room.","characters":["Mira"],"camera":"medium","action":"Mira stands calmly.","style_mode":"character_v2","studio_backdrop":True,"composition":"rear view","sample_time":0.18},
    "128_AR_walk": {"setting":"A bright studio room.","characters":["Noah"],"camera":"medium","action":"Noah walks calmly.","style_mode":"character_v2","studio_backdrop":True,"composition":"three-quarter view","sample_time":0.18},
    "129_AR_group": {"setting":"A bright studio room.","characters":["Ava","Alex","Student Sam","Business Jordan"],"camera":"wide","action":"Ava talks to Alex.","style_mode":"character_v2","studio_backdrop":True,"composition":"group centered","sample_time":0.18},
    "130_AR_city": {"setting":"A residential city street.","characters":["Mira"],"camera":"wide","action":"Mira walks along the pavement.","style_mode":"character_v2","studio_backdrop":False,"composition":"character on the left, three-quarter view","sample_time":0.18},
    "131_AR_glasses": {"setting":"A bright studio room.","characters":["Business Jordan glasses"],"camera":"close_up","action":"Business Jordan glasses smiles happily.","style_mode":"character_v2","studio_backdrop":True,"composition":"front view","sample_time":0.18},
    "07_wide_group": {
        "setting": "A city street.", "characters": ["Alex", "Mira", "Jordan", "Noah"],
        "action": "Alex waves hello to the group.",
        "camera": "wide", "composition": "group centered",
    }
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", default="cartoon-showcase")
    parser.add_argument("--width", type=int, default=540)
    parser.add_argument("--height", type=int, default=960)
    args = parser.parse_args()
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, scene in SCENES.items():
        path = render_scene_png(
            scene, output_dir / f"{name}.png",
            width=args.width, height=args.height, time_seconds=scene.get("sample_time",0.0),
        )
        print(path)


if __name__ == "__main__":
    main()
