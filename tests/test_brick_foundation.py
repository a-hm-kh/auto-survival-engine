import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from engine.production.brick_geometry import box,brick,GRID
from engine.production.brick_character import identity,arm_pose,model
from engine.production.brick_renderer import render_brick_scene,studio_slots,sample_blocks
from engine.production.cartoon_style import resolve_style,LEGACY,BRICK
from engine.production.raster_renderer import render_scene_png

class BrickFoundationTests(unittest.TestCase):
    def test_geometry_bevels_have_unit_normals_and_full_extents(self):
        m=box((48,24,32),"#336699",3.)
        np.testing.assert_allclose(np.ptp(m.vertices,axis=0),(48,24,32))
        np.testing.assert_allclose(np.linalg.norm(m.normals,axis=1),1.,atol=1e-6)
        self.assertTrue(np.any((abs(m.normals[:,0])>.1)&(abs(m.normals[:,1])>.1)))
        self.assertLess(m.triangles.max(),len(m.vertices))

    def test_studs_match_grid_and_contact_top(self):
        parts=brick(3,2,8,"#cc7722")
        self.assertEqual(len(parts),7)
        body=parts[0]
        for p in parts[1:]:
            self.assertAlmostEqual(p.vertices[:,1].min(),body.vertices[:,1].max())
        centers=sorted(set(round(p.vertices[:,0].mean(),4) for p in parts[1:]))
        self.assertEqual(centers,[-GRID,0.,GRID])

    def test_hinges_have_fixed_lengths_and_valid_angles(self):
        for gesture in ("rest","wave","point","talk","walk"):
            for t in np.linspace(0,1,21):
                for sign in (-1,1):
                    a,e,w,r,l,angle=arm_pose(sign,gesture,t)
                    self.assertAlmostEqual(np.linalg.norm(e-a),26.)
                    self.assertAlmostEqual(np.linalg.norm(w-e),24.)
                    self.assertLessEqual(angle,120.)
                    self.assertAlmostEqual(np.linalg.det(r),1.)
                    self.assertAlmostEqual(np.linalg.det(l),1.)
        a,e,w,*_=arm_pose(1,"wave",0)
        self.assertGreater(w[1],e[1])
        a,e,w,*_=arm_pose(1,"point",0)
        self.assertGreater(w[2],e[2])

    def test_model_stable_identity_and_ground(self):
        self.assertEqual(identity("Mira"),identity("Mira"))
        self.assertGreater(len({identity(n)["body"] for n in ("Ava","Mira","Noah","Sam","Alex")}),1)
        for g in ("rest","wave","point","walk"):
            meshes=model("Mira","happy",g,.22)
            v=np.concatenate([m.vertices for m in meshes])
            self.assertGreaterEqual(v[:,1].min(),-1e-6)
            self.assertGreater(v[:,1].max(),185)
            self.assertGreater(np.ptp(v[:,2]),45)
            self.assertTrue(np.isfinite(v).all())

    def test_style_route_is_opt_in_and_repeatable(self):
        self.assertIs(resolve_style({}),LEGACY)
        self.assertIs(resolve_style({"style_mode":"brick_world"}),BRICK)
        with self.assertRaises(ValueError):
            resolve_style({"style_mode":"brick_world","style_controls":{"head_scale":1.2}})
        scene={"style_mode":"brick_world","characters":["Mira"],"action":"Mira waves",
               "composition":"three-quarter view","camera":"medium"}
        with tempfile.TemporaryDirectory() as tmp:
            frames=[]
            for i in range(2):
                p=render_scene_png(scene,Path(tmp)/f"{i}.png",width=320,height=480,time_seconds=.2)
                with Image.open(p) as im:frames.append(im.copy())
            self.assertEqual(frames[0].size,(320,480))
            self.assertEqual(frames[0].tobytes(),frames[1].tobytes())
            self.assertGreater(len(set(frames[0].getdata())),100)

    def test_views_are_distinct(self):
        with tempfile.TemporaryDirectory() as tmp:
            frames=[]
            for i,v in enumerate(("front view","three-quarter view","side view","rear view")):
                p=render_brick_scene({"characters":["Mira"],"composition":v},Path(tmp)/f"{i}.png",width=320,height=480)
                frames.append(p.read_bytes())
            self.assertEqual(len(set(frames)),4)

    def test_stack_is_supported_and_aligned_on_grid(self):
        m=sample_blocks()
        # 1 base + 24 studs, 1 second + 6 studs, 1 upper + 4 studs.
        base,mid,top=m[0],m[25],m[32]
        self.assertAlmostEqual(base.vertices[:,1].min(),0)
        self.assertAlmostEqual(mid.vertices[:,1].min(),base.vertices[:,1].max())
        self.assertAlmostEqual(top.vertices[:,1].min(),mid.vertices[:,1].max())
        for part in (mid,top):
            self.assertLessEqual(part.vertices[:,0].max(),base.vertices[:,0].max())
            self.assertGreaterEqual(part.vertices[:,0].min(),base.vertices[:,0].min())

    def test_staggered_portrait_group_uses_depth(self):
        slots=studio_slots(3)
        self.assertEqual(len(slots),3)
        self.assertEqual(sum(y==0 for _,y,_,_ in slots),2)
        self.assertTrue(any(y>0 and z<0 and k<1 for _,y,z,k in slots))

    def test_polished_cap_is_fitted_and_visor_curves_forward(self):
        from engine.production.brick_wardrobe import cap_meshes
        crown,top,bottom,rim=cap_meshes()
        self.assertAlmostEqual(crown.vertices[:,1].min(),180.)
        self.assertGreater(crown.vertices[:,1].max(),188.)
        self.assertGreater(crown.vertices[:,0].max(),28.)
        self.assertGreater(crown.vertices[:,2].max(),26.)
        self.assertGreater(top.vertices[:,2].max(),40.)
        self.assertGreaterEqual(bottom.vertices[:,1].min(),178.)
        np.testing.assert_allclose(top.vertices-bottom.vertices,
                                   np.tile([0.,2.15,0.],(len(top.vertices),1)),atol=1e-6)
        self.assertTrue(np.all(top.normals[:,1]>0))
        self.assertTrue(np.all(bottom.normals[:,1]<0))
        for m in (crown,top,bottom,rim):
            self.assertTrue(np.isfinite(m.vertices).all())
            np.testing.assert_allclose(np.linalg.norm(m.normals,axis=1),1.,atol=1e-5)

    def test_polished_wardrobe_decals_stay_on_torso_and_are_distinct(self):
        from engine.production.brick_wardrobe import garment,TORSO_PRINT_Z
        palettes=[]
        for name in ("Mira","Worker Noah","Business Jordan glasses"):
            p=identity(name)
            parts=garment(p)
            v=np.concatenate([m.vertices for m in parts])
            self.assertGreater(len(parts),10)
            self.assertGreaterEqual(v[:,0].min(),-28.)
            self.assertLessEqual(v[:,0].max(),28.)
            self.assertGreaterEqual(v[:,1].min(),80.)
            self.assertLessEqual(v[:,1].max(),128.)
            self.assertGreaterEqual(v[:,2].min(),TORSO_PRINT_Z)
            self.assertLess(v[:,2].max(),19.5)
            self.assertTrue(all(m.material=="print" for m in parts))
            palettes.append({m.color for m in parts})
        self.assertEqual(len({frozenset(p) for p in palettes}),3)

    def test_stage2_plastic_and_print_lighting_preserve_distinction(self):
        from engine.production.brick_lighting import shade_pixels
        n=np.asarray([[-.6,.5,.624],[.6,.5,.624],[0.,0.,1.]])
        a=shade_pixels(n,"#477eaa","plastic",-1,"day")
        b=shade_pixels(n,"#477eaa","plastic",1,"day")
        p=shade_pixels(n,"#477eaa","print",-1,"day")
        self.assertGreater(a[0].mean(),a[1].mean())
        self.assertGreater(b[1].mean(),b[0].mean())
        self.assertGreater(a[0].mean(),p[0].mean())
        night=shade_pixels(n,"#477eaa","plastic",-1,"night")
        self.assertLess(night.mean(),a.mean())
        self.assertTrue(np.isfinite(a).all())
        self.assertTrue(((a>=0)&(a<=255)).all())

    def test_stage2_pixel_shader_does_not_change_geometry(self):
        from engine.production.character_mesh import rasterize
        from engine.production.brick_lighting import shade_pixels,ambient_occlusion
        m=box((32,48,28),"#b95e47",3.,(0,24,0))
        a,z=rasterize([m],100,100,1,50,75)
        b,q=rasterize([m],100,100,1,50,75,pixel_shader=shade_pixels)
        np.testing.assert_array_equal(z,q)
        np.testing.assert_array_equal(np.asarray(a)[:,:,3],np.asarray(b)[:,:,3])
        self.assertNotEqual(a.tobytes(),b.tobytes())
        c=ambient_occlusion(b,q,1.)
        np.testing.assert_array_equal(np.asarray(c)[:,:,3],np.asarray(b)[:,:,3])

    def test_stage2_shadow_projection_ground_and_direction(self):
        from engine.production.brick_lighting import project_shadow
        from engine.production.brick_geometry import rx
        rot=rx(math.radians(13))
        n=rot@np.array([0.,1.,0.])
        v=np.array([[0.,0.,0.],[10.,100.,5.],[-10.,200.,10.]])@rot.T
        a=project_shadow(v,n,-1);b=project_shadow(v,n,1)
        np.testing.assert_allclose(a@n,0.,atol=1e-9)
        np.testing.assert_allclose(b@n,0.,atol=1e-9)
        self.assertGreater(a[2,0],v[2,0])
        self.assertLess(b[2,0],v[2,0])
        np.testing.assert_allclose(a[0],v[0])

    def test_stage2_shadow_pixels_and_occlusion_are_bounded(self):
        from engine.production.brick_lighting import ground_shadows,ambient_occlusion
        im=Image.new("RGB",(180,160),"#eeeeee")
        m=box((20,36,20),"#b95e47",2.,(0,18,0))
        ground_shadows(im,[m],np.array([0.,1.,0.]),-1,1.5,90,110,(0,0,0),"day")
        self.assertNotEqual(im.getpixel((90,110)),(238,238,238))
        self.assertEqual(im.getpixel((0,0)),(238,238,238))
        arr=np.full((30,30,4),200,dtype=np.uint8);arr[:,:,3]=255
        depth=np.zeros((30,30),dtype=np.float32);depth[:,15:]=10
        before=Image.fromarray(arr,"RGBA")
        after=np.asarray(ambient_occlusion(before,depth,2.))
        self.assertLess(after[15,13,0],200)
        self.assertEqual(after[15,2,0],200)
        np.testing.assert_array_equal(after[:,:,3],arr[:,:,3])

    def test_stage2_deferred_shader_batches_visible_materials(self):
        from engine.production.character_mesh import rasterize
        from engine.production.brick_lighting import shade_pixels
        calls=[]
        def measured(normals,color,material,key,mode):
            calls.append((color,material,len(normals)))
            return shade_pixels(normals,color,material,key,mode)
        meshes=[box((30,40,20),"#336699",3.,(0,20,0)),
                box((18,20,15),"#336699",2.,(0,20,14))]
        im,z=rasterize(meshes,100,100,1,50,75,pixel_shader=measured)
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0][2],int(np.isfinite(z).sum()))
        self.assertEqual(calls[0][2],int((np.asarray(im)[:,:,3]>0).sum()))

    def test_stage2_wave_framing_uses_real_pose_extent(self):
        from engine.production.brick_renderer import fit_full_body
        from engine.production.brick_geometry import rx,transform
        parts=[transform(m,rotation=rx(math.radians(10))) for m in
               model("Alex","happy","wave",.22)]
        s=fit_full_body(parts,540,4.)
        self.assertLess(s,4.)
        for m in parts:
            self.assertLessEqual(float(np.max(np.abs(m.vertices[:,0])))*s,540*.46+1e-6)
        self.assertEqual(fit_full_body(parts,540,1.),1.)
