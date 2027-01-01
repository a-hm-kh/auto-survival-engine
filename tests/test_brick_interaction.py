import unittest
import tempfile
from pathlib import Path
import numpy as np
from engine.production.brick_interaction import selection,resolve,actor_setup,SEATS
from engine.production.brick_character import model,arm_pose
from engine.production.brick_world import build_set,actor_slots
from engine.production.brick_scale import bounds
from engine.production.raster_renderer import render_scene_png

class BrickInteractionTests(unittest.TestCase):
    def test_intent_selection_and_explicit_override(self):
        for action,mode in (("Mira sits on a bench","sit"),("Alex reads a book","read"),
                            ("Jordan works at the desk","work"),("Mira checks her phone","phone"),
                            ("يجلس على المقعد","sit"),("يقرأ كتابا","read")):
            self.assertEqual(selection({"brick_interaction":"auto","action":action}),mode)
        self.assertEqual(selection({"brick_interaction":"none","action":"Mira sits"}),"none")
        self.assertEqual(selection({"brick_interaction":"auto","action":"Mira walks"}),"none")
        with self.assertRaises(ValueError):selection({"brick_interaction":"invalid"})

    def test_seat_anchors_match_existing_furniture(self):
        for kind,(x,y,z,top,offset) in SEATS.items():
            scene={"brick_environment":"rich","brick_interaction":"sit"}
            a=resolve(scene,kind,1)
            self.assertEqual(a.slot,(x,y,z+offset))
            self.assertAlmostEqual(y+a.seat,top)
            meshes=build_set(kind,False,"rich").objects
            # At least one existing solid surface supports the pelvis.
            self.assertTrue(any(abs(m.vertices[:,1].max()-top)<.01 and
                m.vertices[:,0].min()<=x<=m.vertices[:,0].max() and
                m.vertices[:,2].min()<=z+offset<=m.vertices[:,2].max()
                for m in meshes),kind)
            pts=model("Mira",seat=a.seat)
            lo,hi=bounds(pts)
            self.assertGreater(lo[1],0.)
            self.assertLess(hi[1],205.)
            pelvis=next(m for m in pts if np.allclose(np.ptp(m.vertices,axis=0),(59,16,36)))
            self.assertAlmostEqual(pelvis.vertices[:,1].min(),a.seat)
        self.assertEqual(resolve({"brick_environment":"classic","brick_interaction":"sit"},"park",1).name,"none")

    def test_work_pose_and_other_cast_anchors(self):
        for phase in np.linspace(0.,1.,9):
            for sign in (-1,1):
                a,e,w,_,_,_=arm_pose(sign,"desk_work",float(phase),animated=True)
                self.assertAlmostEqual(np.linalg.norm(e-a),26.)
                self.assertAlmostEqual(np.linalg.norm(w-e),24.)
                self.assertGreater(w[2],35.)
        slots=actor_slots(build_set("office",False,"rich"),2)
        moved,a,gesture,prop=actor_setup({"brick_environment":"rich","brick_interaction":"work"},"office",slots,"walk","none")
        self.assertEqual(moved[1],slots[1])
        self.assertEqual(gesture,"desk_work")
        self.assertEqual(prop,"none")
        self.assertGreater(a.seat,0.)
        self.assertEqual(resolve({"brick_environment":"rich","brick_interaction":"work"},"park",1).name,"none")

    def test_real_seated_still_and_animated_frames(self):
        from PIL import Image
        base={"style_mode":"brick_world","brick_environment":"rich","setting":"An office",
              "characters":["Business Jordan glasses"],"camera":"medium"}
        with tempfile.TemporaryDirectory() as tmp:
            images=[]
            for i,options in enumerate(({},{"brick_interaction":"work"},{"brick_interaction":"work","brick_animation":True})):
                path=render_scene_png({**base,**options},Path(tmp)/f"{i}.png",width=320,height=480,time_seconds=.2)
                with Image.open(path) as im:
                    self.assertEqual(im.size,(320,480))
                    images.append(np.array(im))
            self.assertGreater(np.count_nonzero(np.any(images[0]!=images[1],axis=-1)),1000)
            self.assertGreater(np.count_nonzero(np.any(images[1]!=images[2],axis=-1)),20)

    def test_seated_shins_and_shoes_clear_seat_front(self):
        from engine.production.brick_character import seated_legs,identity
        fronts={"street":24.,"house":24.,"park":24.,"office":28.5,
                "classroom":28.5,"living_room":39.}
        for kind,(x,y,z,top,offset) in SEATS.items():
            parts=seated_legs(identity("Mira"),top-y)
            for part in parts:
                # All geometry below the seat top (apart from the tiny
                # hip-joint overlap) must be beyond the front edge.
                if part.vertices[:,1].min()<top-y-1.:
                    self.assertGreaterEqual(offset+part.vertices[:,2].min(),fronts[kind],kind)

    def test_production_records_effective_interaction(self):
        from engine.production.brick_director import prepare_scene
        base={"style_mode":"brick_world","setting":"An office","characters":["Jordan"],
              "action":"Jordan works at the desk","brick_animation":True}
        self.assertEqual(prepare_scene(base,production=True)["brick_interaction"],"work")
        self.assertEqual(prepare_scene({**base,"setting":"A garden park"},production=True)["brick_interaction"],"none")
        self.assertEqual(prepare_scene({**base,"studio_backdrop":True},production=True)["brick_interaction"],"none")
        self.assertEqual(prepare_scene({**base,"brick_interaction":"none"},production=True)["brick_interaction"],"none")
        for gesture in ("read","phone"):
            a=arm_pose(1,gesture,0.,animated=True)[2]
            b=arm_pose(1,gesture,.3,animated=True)[2]
            self.assertGreater(np.linalg.norm(a-b),.1)
