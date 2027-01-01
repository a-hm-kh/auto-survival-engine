import unittest
import math
import tempfile
from pathlib import Path
import numpy as np
from engine.production.brick_director import prepare_scene,shot_kind,camera_pose,traffic_overview
from engine.production.brick_traffic import QUEUE_X,queue_assets
from engine.production.raster_renderer import render_scene_png
from engine.production.brick_world import static_world_frame

class BrickDirectorTests(unittest.TestCase):
    def test_video_default_and_explicit_legacy(self):
        s={"style_mode":"brick_world","setting":"A city street","characters":["Noah"]}
        self.assertEqual(prepare_scene(s,production=True)["brick_environment"],"rich")
        self.assertEqual(prepare_scene({**s,"brick_environment":"classic"},production=True)["brick_environment"],"classic")
        self.assertEqual(prepare_scene({"style_mode":"legacy"},production=True),{"style_mode":"legacy"})
        self.assertNotIn("brick_environment",s)

    def test_arabic_and_english_scope_select_aerial_not_dialogue(self):
        base={"style_mode":"brick_world","brick_animation":True,"characters":["Noah"],"setting":"A city street"}
        for text in ("في المدينة يوجد ازدحام مروري خانق","There is heavy traffic in the city","Traffic congestion is severe"):
            s=prepare_scene({**base,"narration":text})
            self.assertEqual(s["brick_shot"],"aerial")
            self.assertTrue(s["brick_traffic"])
            self.assertTrue(traffic_overview(s,"street"))
        s=prepare_scene({**base,"narration":"I work in the city."})
        self.assertEqual(s["brick_shot"],"eye_level")
        self.assertEqual(shot_kind({**s,"brick_shot":"auto","camera":"overhead"}),"aerial")
        self.assertEqual(shot_kind({**s,"brick_shot":"eye_level","camera":"overhead"}),"eye_level")

    def test_physical_elevation_independent_of_shot_size(self):
        slots=[(0.,1.,205.)]
        for camera in ("wide","medium","close_up"):
            s,r,t=camera_pose({"camera":camera},720,1280,camera,"street",slots,(0,200,100))
            self.assertAlmostEqual(r[1,1],1.)
            self.assertAlmostEqual(r[2,1],0.)
            self.assertGreater(t[1],140.)
        a,r,_=camera_pose({"camera":"wide","brick_shot":"aerial"},720,1280,"wide","street",[],(0,200,100))
        self.assertGreater(r[2,1],.7)
        b,_,_=camera_pose({"camera":"wide"},720,1280,"wide","street",slots,(0,200,100))
        self.assertLess(a,b)
        self.assertGreater(min(abs(x-120.) for x in QUEUE_X),470.)
        self.assertGreater(len(queue_assets()),100)

    def test_rich_motion_and_still_use_same_director(self):
        s={"style_mode":"brick_world","brick_environment":"rich","setting":"A city street",
           "characters":["Noah"],"camera":"medium","action":"Noah talks to the camera","duration_seconds":1.}
        with tempfile.TemporaryDirectory() as tmp:
            a=render_scene_png(s,Path(tmp)/"still.png",width=320,height=480,time_seconds=.1)
            b=render_scene_png({**s,"brick_animation":True},Path(tmp)/"motion.png",width=320,height=480,time_seconds=.1)
            from PIL import Image
            x=np.asarray(Image.open(a)).astype(float);y=np.asarray(Image.open(b)).astype(float)
            # Identical camera/environment, small local AO differences allowed.
            self.assertLess(np.mean(np.abs(x-y)),5.)
        static_world_frame.cache_clear()

    def test_dialogue_hinges_move_without_changing_lengths(self):
        from engine.production.brick_character import arm_pose
        a,e,w,_,_,_=arm_pose(1,"talk",0.,animated=True)
        b,f,q,_,_,_=arm_pose(1,"talk",.3,animated=True)
        np.testing.assert_array_equal(a,b)
        self.assertGreater(np.linalg.norm(w-q),1.)
        for root,elbow,wrist in ((a,e,w),(b,f,q)):
            self.assertAlmostEqual(np.linalg.norm(elbow-root),26.)
            self.assertAlmostEqual(np.linalg.norm(wrist-elbow),24.)
        old=arm_pose(1,"talk",0.)
        np.testing.assert_array_equal(old[2],arm_pose(1,"talk",.3)[2])
