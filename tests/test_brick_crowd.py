import math
import unittest
import tempfile
from pathlib import Path
import numpy as np
from engine.production.brick_crowd import density,footprint,clear_rect,obstacle_bounds,walking,lite_walker,ordinary_vehicles
from engine.production.brick_world import build_set,actor_slots,world_population
from engine.production.brick_scale import bounds,ROAD_MIN,ROAD_MAX,BACK_LANE
from engine.production.brick_character import model
from engine.production.brick_director import prepare_scene
from engine.production.raster_renderer import render_scene_png

class BrickCrowdTests(unittest.TestCase):
    def test_crowd_profile_and_deterministic_clearance(self):
        self.assertEqual(density({}),"off")
        self.assertEqual(prepare_scene({"style_mode":"brick_world"},production=True)["brick_crowd"],"auto")
        with self.assertRaises(ValueError):density({"brick_crowd":"unknown"})
        for kind in ("street","house","park","office","living_room","classroom"):
            set_=build_set(kind,False,"rich")
            slots=tuple(actor_slots(set_,1))
            people=world_population(kind,False,"rich",slots,"busy")
            self.assertTrue(people,kind)
            self.assertEqual(people,world_population(kind,False,"rich",slots,"busy"))
            self.assertLessEqual(sum(p.travel>0 for p in people),1)
            reserved=list(obstacle_bounds(set_.objects))
            reserved.extend((x-130,x+130,z-72,z+72) for x,y,z in slots)
            for person in people:
                rect=footprint(person)
                self.assertTrue(clear_rect(rect,np.asarray(reserved).reshape(-1,4)),kind)
                reserved.append(rect)
                if kind in ("street","house"):
                    self.assertTrue(rect[3]<ROAD_MIN or rect[2]>ROAD_MAX)
            self.assertFalse(world_population(kind,False,"rich",slots,"off"))

    def test_walker_stays_grounded_and_uses_same_physical_scale(self):
        from engine.production.brick_crowd import Person
        p=Person("Lina",(0.,.7,500.),math.pi/2,36.)
        for time in np.linspace(0,2,9):
            meshes,slot=walking(p,float(time),2.)
            lo,hi=bounds(meshes)
            self.assertAlmostEqual(lo[1],.7,places=6)
            self.assertTrue(190<hi[1]-lo[1]<215)
            self.assertLessEqual(abs(slot[0]),36.)
        self.assertLess(sum(len(m.triangles) for m in lite_walker("Lina",.2)),
                        sum(len(m.triangles) for m in model("Lina","happy","walk",.2,animated=True)))

    def test_ordinary_traffic_stays_in_opposite_lane(self):
        lo,hi=bounds(ordinary_vehicles("street"))
        self.assertAlmostEqual(lo[1],-4.)
        self.assertGreater(lo[2],ROAD_MIN)
        self.assertLess(hi[2],BACK_LANE+180.)
        self.assertFalse(ordinary_vehicles("park"))

    def test_actual_population_changes_rendered_image(self):
        scene={"style_mode":"brick_world","brick_environment":"rich","setting":"A garden park",
               "characters":["Mira"],"camera":"wide"}
        with tempfile.TemporaryDirectory() as tmp:
            a=render_scene_png(scene,Path(tmp)/"empty.png",width=320,height=480)
            b=render_scene_png({**scene,"brick_crowd":"busy"},Path(tmp)/"busy.png",width=320,height=480)
            from PIL import Image
            x=np.array(Image.open(a));y=np.array(Image.open(b))
            self.assertGreater(np.count_nonzero(np.any(x!=y,axis=-1)),500)

    def test_secondary_car_swept_path_clear_and_forward(self):
        from engine.production.brick_crowd import secondary_traffic,parked_vehicles,secondary_traffic_meshes
        for kind in ("street","house"):
            parked_lo,parked_hi=bounds(parked_vehicles(kind))
            centers=[]
            for time in np.linspace(0,2,11):
                parts,center,dx=secondary_traffic(kind,float(time),2.)
                lo,hi=bounds(parts)
                self.assertGreater(lo[0]-parked_hi[0],300.)
                self.assertGreater(lo[2],ROAD_MIN)
                self.assertLess(hi[2],BACK_LANE+180.)
                self.assertAlmostEqual(lo[1],-4.)
                self.assertGreater(len(secondary_traffic_meshes(kind,float(time),2.)),len(parts))
                centers.append(center[0])
            self.assertTrue(all(a>b for a,b in zip(centers,centers[1:])))
            self.assertAlmostEqual(centers[0]-centers[-1],140.)
        self.assertEqual(secondary_traffic("park",0.,1.),((),None,0.))

    def test_reverse_walker_faces_direction_of_travel(self):
        from engine.production.brick_crowd import Person
        p=Person("Lina",(180.,.6,100.),-math.pi/2,36.,-1)
        a,first=walking(p,0.,2.)
        b,last=walking(p,2.,2.)
        self.assertGreater(first[0],last[0])
        self.assertAlmostEqual(first[0]-last[0],72.)
        self.assertAlmostEqual(bounds(a)[0][1],.6)
        self.assertAlmostEqual(bounds(b)[0][1],.6)

    def test_animated_crowd_without_main_cast_uses_uniform_clock(self):
        from engine.production.video_export import production_frame_schedule
        scene={"style_mode":"brick_world","brick_animation":True,"brick_environment":"rich",
               "brick_crowd":"auto","visual_type":"environment","setting":"A city street",
               "characters":[]}
        schedule,active=production_frame_schedule(scene,1.,30)
        self.assertTrue(active)
        self.assertEqual(len(schedule),30)

    def test_actual_ordinary_traffic_frames_change_and_reuse_background(self):
        from engine.production.brick_world import static_world_frame
        from PIL import Image
        static_world_frame.cache_clear()
        scene={"style_mode":"brick_world","brick_environment":"rich","brick_animation":True,
               "brick_crowd":"busy","setting":"A city street","characters":[],
               "visual_type":"environment","camera":"wide","duration_seconds":2.}
        with tempfile.TemporaryDirectory() as tmp:
            a=render_scene_png(scene,Path(tmp)/"a.png",width=320,height=480,time_seconds=0.)
            b=render_scene_png(scene,Path(tmp)/"b.png",width=320,height=480,time_seconds=1.8)
            x=np.asarray(Image.open(a));y=np.asarray(Image.open(b))
            self.assertGreater(np.count_nonzero(np.any(x!=y,axis=-1)),100)
            self.assertEqual(static_world_frame.cache_info().misses,1)
            self.assertGreaterEqual(static_world_frame.cache_info().hits,1)
        static_world_frame.cache_clear()

    def test_eye_level_prefers_near_sidewalk_and_keeps_actor_clear(self):
        from engine.production.brick_crowd import candidate_slots
        main=tuple(actor_slots(build_set("street",False,"rich"),1))
        slots=candidate_slots("street",main)
        self.assertTrue(all(p[2]>ROAD_MAX for p in slots[:13]))
        self.assertTrue(all(p[2]<ROAD_MIN for p in candidate_slots("street",main,True)[:13]))
        for kind in ("street","house"):
            set_=build_set(kind,False,"rich")
            anchors=tuple(actor_slots(set_,1))
            people=world_population(kind,False,"rich",anchors,"busy")
            self.assertTrue(any(p.slot[2]>ROAD_MAX and abs(p.slot[0]-anchors[0][0])<=380.
                                for p in people),kind)
            for p in people:
                for x,y,z in anchors:
                    if p.slot[2]>z+80.:
                        self.assertGreaterEqual(abs(p.slot[0]-x),175.)

    def test_population_wide_composition_preserves_eye_level_and_legacy(self):
        from engine.production.brick_director import vertical_anchor,camera_pose
        scene={"brick_crowd":"busy","brick_shot":"eye_level","camera":"wide"}
        self.assertEqual(vertical_anchor(scene,"wide",True),.59)
        self.assertEqual(vertical_anchor({"brick_crowd":"off"},"wide",True),.49)
        self.assertEqual(vertical_anchor({**scene,"brick_shot":"aerial"},"wide",True),.49)
        self.assertEqual(vertical_anchor(scene,"medium",True),.49)
        _,r,_=camera_pose(scene,540,960,"wide","street",[(0.,.7,385.)],(0,0,0))
        self.assertAlmostEqual(r[1,1],1.)
