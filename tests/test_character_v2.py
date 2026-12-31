"""Regression checks for the independent real-geometry character renderer."""
import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image,ImageChops
from engine.production.character_mesh import ellipsoid,rasterize,swept,MATERIALS
from engine.production.character_model import identity,pose,character_model,view_angle
from engine.production.cartoon_style import resolve_style,LEGACY,CHARACTER_V2
from engine.production.raster_renderer import render_scene_png

class CharacterV2Tests(unittest.TestCase):
    def test_style_is_opt_in_and_rejects_old_controls(self):
        self.assertIs(resolve_style({}),LEGACY)
        self.assertIs(resolve_style({"style_mode":"character_v2"}),CHARACTER_V2)
        with self.assertRaises(ValueError):
            resolve_style({"style_mode":"character_v2","style_controls":{"head_scale":1.2}})

    def test_real_depth_buffer_is_order_independent(self):
        a=ellipsoid((0,25,0),(15,20,10),"#cc3322")
        b=ellipsoid((0,25,12),(10,14,6),"#2755bb")
        i,z=rasterize([a,b],100,100,1,50,80)
        j,w=rasterize([b,a],100,100,1,50,80)
        self.assertEqual(i.tobytes(),j.tobytes())
        self.assertAlmostEqual(float(z[55,50]),float(w[55,50]))
        self.assertGreater(z[55,50],12)
        self.assertGreater(i.getpixel((50,55))[2],i.getpixel((50,55))[0])

    def test_three_dimensional_joint_lengths_and_ground_contact(self):
        for name in ("Mira","Alex","Student Sam","Business Jordan"):
            b=identity(name)["body"]
            for g in ("rest","wave","point","talk","think","walk"):
                for time in (0,.2,.4):
                    arms,legs=pose(b,g,time)
                    for group,l1,l2 in ((arms,b.upper_arm,b.forearm),(legs,b.thigh,b.shin)):
                        for a,e,w in group:
                            self.assertAlmostEqual(np.linalg.norm(e-a),l1,places=5)
                            self.assertAlmostEqual(np.linalg.norm(w-e),l2,places=5)
                    self.assertLess(abs(min(leg[2][1] for leg in legs)-14),2)

    def test_model_is_spatial_and_has_adult_stylised_proportions(self):
        model=character_model("Mira")
        v=np.concatenate([m.vertices for m in model])
        self.assertGreater(np.ptp(v[:,2]),45)
        self.assertGreater(v[:,1].max(),380)
        self.assertLess(v[:,1].max(),410)
        self.assertGreaterEqual(v[:,1].min(),-5)
        self.assertLess(np.max(np.abs(v[:,0])),130)
        for m in model:
            self.assertTrue(np.isfinite(m.vertices).all())
            self.assertTrue(np.isfinite(m.normals).all())
            self.assertIn(m.material,MATERIALS)

    def test_connected_sweep_normals_and_shared_rings(self):
        m=swept([(0,0,0,5,4),(0,15,2,5,4),(9,25,5,4,3),(20,30,5,2,2)],"#b98c65")
        self.assertTrue(np.isfinite(m.normals).all())
        self.assertGreater(np.ptp(m.vertices[:,2]),5)
        self.assertTrue(np.allclose(np.linalg.norm(m.normals,axis=1),1,atol=1e-5))
        self.assertLess(m.triangles.max(),len(m.vertices))

    def test_turnaround_changes_projected_mesh_not_only_face_offsets(self):
        m=character_model("Mira")
        images=[rasterize(m,220,410,1,110,400,view_angle(v))[0] for v in
                ("front view","three-quarter view","profile view","rear view")]
        self.assertEqual(len({i.tobytes() for i in images}),4)
        for i in images:
            self.assertGreater(i.getbbox()[3]-i.getbbox()[1],375)
            self.assertGreater(len(set(i.getdata())),200)

    def test_real_raster_route_and_repeatability(self):
        scene={"style_mode":"character_v2","studio_backdrop":True,
               "characters":["Mira"],"setting":"A bright studio room.",
               "camera":"medium","composition":"three-quarter view","action":"Mira smiles happily."}
        with tempfile.TemporaryDirectory() as temp:
            a=render_scene_png(scene,Path(temp)/"a.png",width=320,height=480)
            b=render_scene_png(scene,Path(temp)/"b.png",width=320,height=480)
            with Image.open(a) as i,Image.open(b) as j:
                self.assertEqual(i.size,(320,480))
                self.assertEqual(i.tobytes(),j.tobytes())
                self.assertGreater(len(set(i.getdata())),200)

    def test_loft_surface_and_attachment_sampler_agree(self):
        from engine.production.character_mesh import loft,loft_front
        rows=[(0,0,0,4,3),(10,0,1,9,5),(20,0,2,6,4),(30,0,0,2,1)]
        m=loft(rows,'#aaaaaa',segments=40,steps=4)
        for i in range(0,len(m.vertices),40):
            p=m.vertices[i+10]
            self.assertAlmostEqual(p[2],loft_front(rows,p[0],p[1]),places=6)

    def test_inset_shoulder_sockets_and_deeper_torso(self):
        for name in ('Mira','Alex','Business Jordan'):
            b=identity(name)['body']
            arms,_=pose(b)
            self.assertGreaterEqual(b.depth,21)
            for a,_,_ in arms:
                self.assertAlmostEqual(abs(a[0]),b.shoulder-5)
