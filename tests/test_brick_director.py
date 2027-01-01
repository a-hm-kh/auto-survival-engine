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

    def test_aerial_neighborhood_is_metric_and_clear_of_main_road(self):
        from engine.production.brick_traffic import AERIAL_BLOCKS,aerial_city_assets
        from engine.production.brick_scale import bounds,metres,ROAD_MAX
        from engine.production.brick_enrichment import foreground_details
        from engine.production.brick_world import build_set,actor_slots
        self.assertGreaterEqual(len(AERIAL_BLOCKS),8)
        for x,z,width,depth,height,c in AERIAL_BLOCKS:
            self.assertGreater(z-depth/2,ROAD_MAX+400)
            self.assertGreater(metres(width),4.)
            self.assertGreater(metres(depth),3.)
        for i,(x,z,width,depth,h,c) in enumerate(AERIAL_BLOCKS):
            for x2,z2,w2,d2,h2,c2 in AERIAL_BLOCKS[i+1:]:
                self.assertTrue(abs(x-x2)>=(width+w2)/2 or abs(z-z2)>=(depth+d2)/2)
        lo,hi=bounds(aerial_city_assets())
        self.assertGreater(lo[2],ROAD_MAX+400)
        self.assertGreater(hi[2],2000.)
        self.assertTrue(np.isfinite(hi).all())
        for kind in ("street","house","park"):
            lo,hi=bounds(foreground_details(kind))
            slots=actor_slots(build_set(kind,False,"rich"),6)
            self.assertGreater(lo[2],max(s[2] for s in slots)+30.)
            self.assertLess(hi[1],55.)

    def test_aerial_blocks_project_into_foreground_not_main_road(self):
        from engine.production.brick_traffic import AERIAL_BLOCKS
        from engine.production.brick_perspective import lens,screen_points
        w,h=540,960
        scale,rot,target=camera_pose({"brick_shot":"aerial"},w,h,"wide","street",[],(0,0,0))
        target=rot@target
        camera=lens(target,scale,w,focal_ratio=3.)
        cx=w*.5-target[0]*scale; floor=h*.49+target[1]*scale
        street=screen_points(np.array([[0.,-4.,-80.]])@rot.T,scale,cx,floor,camera)[0]
        points=np.array([[x,0.,z] for x,z,*_ in AERIAL_BLOCKS])
        projected=screen_points(points@rot.T,scale,cx,floor,camera)
        self.assertTrue(np.all(projected[:,1]>street[1]+70.))
        self.assertTrue(np.any((projected[:,0]>0)&(projected[:,0]<w)&
                               (projected[:,1]>h*.70)&(projected[:,1]<h)))
