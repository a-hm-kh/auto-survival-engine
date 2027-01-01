"""World stage: asset scale, real floor positions, scene selection and rendering."""
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from engine.production.brick_assets import *
from engine.production.brick_world import world_kind,build_set,actor_slots,world_camera
from engine.production.raster_renderer import render_scene_png

class BrickWorldTests(unittest.TestCase):
    def test_world_selection_and_legacy_studio(self):
        self.assertIsNone(world_kind({"setting":"city street","studio_backdrop":True}))
        self.assertIsNone(world_kind({"setting":"studio"}))
        self.assertEqual(world_kind({"setting":"شارع في مدينة"}),"street")
        self.assertEqual(world_kind({"setting":"A living room"}),"living_room")
        self.assertEqual(world_kind({"brick_world_set":"classroom"}),"classroom")
        with self.assertRaises(ValueError):world_kind({"brick_world_set":"unrecognized"})

    def test_asset_proportions_and_grounded_car(self):
        self.assertGreater(DOOR,ADULT)
        self.assertGreater(STOREY,DOOR)
        self.assertGreater(LANE,180)
        v=np.concatenate([m.vertices for m in car((0,0,0))])
        self.assertAlmostEqual(v[:,1].min(),0.)
        self.assertGreater(np.ptp(v[:,0]),ADULT*2)
        self.assertLess(v[:,1].max(),ADULT)
        furniture=np.concatenate([m.vertices for m in desk((0,0,0))])
        self.assertAlmostEqual(furniture[:,1].min(),0.)
        self.assertLess(furniture[:,1].max(),ADULT*.5)

    def test_scene_assets_are_finite_and_actor_anchors_common_plane(self):
        for kind in ("street","house","office","living_room","classroom","park"):
            s=build_set(kind)
            self.assertGreater(len(s.ground),0)
            self.assertGreater(len(s.objects),5)
            self.assertTrue(all(np.isfinite(m.vertices).all() for m in s.ground+s.objects))
            slots=actor_slots(s,6)
            self.assertEqual(len(slots),6)
            self.assertEqual(len({p[1] for p in slots}),1)
            self.assertEqual(len(set(slots)),6)
            self.assertTrue(all(np.linalg.norm(np.array(a)-np.array(b))>=140
                                for i,a in enumerate(slots) for b in slots[i+1:]))

    def test_common_camera_scale_and_orthogonal_rotation(self):
        for kind in ("street","office"):
            a,r=world_camera(540,960,"wide",kind,1)
            b,q=world_camera(540,960,"medium",kind,1)
            self.assertGreater(b,a)
            np.testing.assert_allclose(r@r.T,np.eye(3),atol=1e-7)
            self.assertAlmostEqual(np.linalg.det(q),1.)

    def test_world_route_renders_distinct_local_sets(self):
        with tempfile.TemporaryDirectory() as temp:
            data=[]
            for i,setting in enumerate(("A city street","An office","A garden park")):
                p=render_scene_png({"style_mode":"brick_world","setting":setting,
                      "characters":["Mira"],"camera":"wide"},
                      Path(temp)/f"{i}.png",width=320,height=480)
                with Image.open(p) as im:
                    self.assertEqual(im.size,(320,480))
                    self.assertGreater(len(set(im.getdata())),500)
                    data.append(im.tobytes())
            self.assertEqual(len(set(data)),3)

    def test_continuous_world_ground_covers_portrait_foreground(self):
        from engine.production.brick_world import grid_floor
        floor=grid_floor(2400,-316,2700,.6,"#c9ad90","#b49b81")
        v=floor[0].vertices
        self.assertAlmostEqual(v[:,1].max(),.6)
        self.assertGreater(v[:,2].max(),2500.)
        self.assertLess(v[:,2].min(),-300.)
        self.assertTrue(all(np.isfinite(m.vertices).all() for m in floor))

    def test_world_closeup_uses_tighter_lens_than_full_body(self):
        from engine.production.brick_world import world_camera
        a,_=world_camera(540,960,"medium","office",1)
        b,_=world_camera(540,960,"medium_close_up","office",1)
        c,_=world_camera(540,960,"close_up","office",1)
        d,_=world_camera(540,960,"extreme_close_up","office",1)
        self.assertTrue(a<b<c<d)

    def test_rich_world_geometry_and_clear_corridors(self):
        from engine.production.brick_enrichment import additions
        for kind in ("street","house","office","living_room","classroom","park"):
            old=build_set(kind)
            before=len(old.objects)
            rich=build_set(kind,False,"rich")
            self.assertGreater(len(rich.objects),before+15,kind)
            self.assertEqual(len(old.objects),before)
            if kind in ("street","house"):
                from engine.production.brick_scale import road_anchor,FRONT_LANE
                self.assertEqual(tuple(road_anchor(slot) for slot in old.slots),rich.slots)
                self.assertEqual(rich.vehicle_origin,(old.vehicle_origin[0],-4.,FRONT_LANE))
                self.assertTrue(set(map(id,rich.vehicle)).issubset(set(map(id,rich.objects))))
            else:
                self.assertEqual(old.slots,rich.slots)
                self.assertEqual(old.vehicle_origin,rich.vehicle_origin)
            self.assertTrue(all(np.isfinite(m.vertices).all() for m in rich.objects))
            for parts,_ in additions(kind,False):
                v=np.concatenate([m.vertices for m in parts])
                if kind in ("street","house"):
                    self.assertTrue(v[:,2].max()<=-260 or v[:,2].min()>=100,kind)
                else:
                    self.assertLess(v[:,2].max(),100,kind)

    def test_rich_world_cache_and_profile(self):
        from engine.production.brick_enrichment import profile
        self.assertEqual(profile({}),"classic")
        with self.assertRaises(ValueError):profile({"brick_environment":"bad"})
        self.assertIsNot(build_set("park"),build_set("park",False,"rich"))
        self.assertIs(build_set("park",False,"rich"),build_set("park",False,"rich"))

    def test_rich_park_render_changes_actual_pixels(self):
        with tempfile.TemporaryDirectory() as tmp:
            frames=[]
            for mode in ("classic","rich"):
                path=render_scene_png({"style_mode":"brick_world","setting":"A garden park",
                    "characters":["Mira"],"camera":"wide","brick_environment":mode},
                    Path(tmp)/(mode+".png"),width=320,height=480)
                with Image.open(path) as im:
                    self.assertEqual(im.size,(320,480))
                    frames.append(np.asarray(im).copy())
            self.assertGreater(np.count_nonzero(np.any(frames[0]!=frames[1],axis=-1)),1500)

    def test_rich_perspective_scale_and_occlusion(self):
        from engine.production.brick_perspective import lens,screen_points,clip_triangle
        from engine.production.character_mesh import rasterize
        cam=lens((0,0,0),1.,540)
        a=screen_points(np.array([[-50.,0.,0.],[50.,0.,0.]]),1.,270,480,cam)
        b=screen_points(np.array([[-50.,0.,-500.],[50.,0.,-500.]]),1.,270,480,cam)
        self.assertLess(b[1,0]-b[0,0],a[1,0]-a[0,0])
        near=tile((30,30,2),"#bb4422",(0,0,30))
        far=tile((60,60,2),"#2244bb",(0,0,-80))
        im,z=rasterize([near,far],120,120,1.,60,60,perspective=cam)
        self.assertGreater(z[60,60],25.)
        p=np.array([[0.,0.,0.],[20.,0.,cam[2]+10.],[0.,20.,0.]])
        tris=clip_triangle(p,np.ones((3,3)),cam)
        self.assertEqual(len(tris),2)
        self.assertTrue(all(np.max(v[:,2])<=cam[2]-8.+1e-7 for v,n in tris))

    def test_endless_ground_covers_foreground_and_has_no_finite_edge(self):
        from engine.production.brick_perspective import endless_ground,lens
        from engine.production.brick_geometry import rx
        rot=rx(math.radians(19))
        target=rot@np.array((0.,180.,100.))
        cam=lens(target,1.,320)
        im=Image.new("RGB",(320,480),"#b4c8d0")
        rgb,z,mask=endless_ground(320,480,1.,160-target[0],280+target[1],cam,
                                 rot@np.array((0.,1.,0.)),(140,160,130),im)
        self.assertTrue(mask[-1].all())
        self.assertTrue(np.isfinite(z[-1]).all())
        self.assertTrue(np.any(~mask))
        self.assertEqual(rgb.shape,(480,320,3))

    def test_perspective_ground_shadow_draws_clipped_triangles(self):
        from engine.production.brick_perspective import lens
        from engine.production.brick_lighting import ground_shadows
        from engine.production.brick_geometry import rx,transform
        rot=rx(math.radians(19))
        target=rot@np.array((0.,50.,0.))
        cam=lens(target,1.,320)
        m=transform(box((30,60,30),"#ad7755",3.,(0,30,0)),rotation=rot)
        im=Image.new("RGB",(320,480),"#eeeeee")
        ground_shadows(im,[m],rot@np.array((0.,1.,0.)),-1,1.,160,300,(0,0,0),"day",perspective=cam)
        self.assertGreater(np.count_nonzero(np.any(np.asarray(im)!=238,axis=2)),50)

    def test_continuation_color_is_not_faded_with_distance(self):
        from engine.production.brick_perspective import endless_ground,lens,distance_haze
        from engine.production.brick_geometry import rx
        rot=rx(math.radians(19)); target=rot@np.array((0.,180.,100.))
        cam=lens(target,1.,320)
        rgb,z,mask=endless_ground(320,480,1.,160-target[0],280+target[1],cam,
                                 rot[:,1],(140,160,130),Image.new("RGB",(320,480),"#b4c8d0"))
        self.assertGreater(np.ptp(z[mask]),1000.)
        np.testing.assert_array_equal(np.unique(rgb[mask],axis=0),[[140,160,130]])
        layer=Image.new("RGBA",(3,1),(32,120,68,255))
        self.assertEqual(distance_haze(layer,np.array([[0.,-1000.,-9000.]]),cam,"day").tobytes(),layer.tobytes())

    def test_analytic_floor_preserves_material_and_depth(self):
        from engine.production.brick_terrain import continuous_floor,bands
        from engine.production.brick_perspective import lens
        from engine.production.brick_geometry import rx
        rot=rx(math.radians(19)); target=rot@np.array((0.,150.,100.))
        cam=lens(target,1.,320)
        im,z,valid=continuous_floor(320,480,1.,160-target[0],280+target[1],cam,
                         rot,"park",-1,"day",Image.new("RGB",(320,480),"#bad0dd"))
        self.assertTrue(valid[-1].all())
        self.assertGreater(np.ptp(z[valid]),1000.)
        self.assertEqual(bands("park")[0][3],bands("park")[-1][3])
        rgb=np.asarray(im)
        self.assertTrue(np.any(rgb[valid,1]>rgb[valid,0]))
        self.assertTrue(np.any(~valid))

    def test_rich_night_keeps_color_and_improves_visibility(self):
        from engine.production.brick_lighting import shade_pixels,rich_shade_pixels
        n=np.array([[0.,0.,1.],[0.,1.,0.]])
        old=shade_pixels(n,"#d6a83e","plastic",-1,"night")
        new=rich_shade_pixels(n,"#d6a83e","plastic",-1,"night")
        self.assertGreater(new.mean(),old.mean())
        self.assertGreater(np.mean(new[:,0]-new[:,2]),np.mean(old[:,0]-old[:,2]))
        day=rich_shade_pixels(n,"#d6a83e","plastic",-1,"day")
        self.assertLess(new.mean(),day.mean())

    def test_metric_asset_dimensions_in_metres(self):
        from engine.production.brick_scale import metres,bounds,LANE_WIDTH,ROAD_MIN,ROAD_MAX
        from engine.production.brick_character import model
        def size(parts):
            lo,hi=bounds(parts)
            return metres(hi-lo)
        person=size(model("Mira"))
        self.assertTrue(1.65<person[1]<1.82)
        vehicle=size(car((0,0,0),metric=True))
        self.assertTrue(4.2<vehicle[0]<4.6)
        self.assertTrue(1.7<vehicle[2]<2.05)
        self.assertTrue(1.4<vehicle[1]<1.65)
        self.assertTrue(2.9<metres(LANE_WIDTH)<3.5)
        self.assertAlmostEqual(ROAD_MAX-ROAD_MIN,2*LANE_WIDTH)
        self.assertTrue(4.<size(tree((0,0,0),metric=True))[1]<5.)
        self.assertTrue(5.5<size(lamp((0,0,0),metric=True))[1]<6.5)
        self.assertTrue(2.0<metres(DOOR)<2.2)
        self.assertTrue(2.6<metres(STOREY)<3.2)
        self.assertTrue(.72<size(desk((0,0,0)))[1]<.85)
        self.assertTrue(.43<metres(57)<.53)

    def test_metric_road_car_clearance_and_static_motion_identity(self):
        from engine.production.brick_scale import bounds,ROAD_MIN,ROAD_MAX,FRONT_LANE,LANE_WIDTH
        from engine.production.brick_terrain import bands
        from engine.production.brick_traffic import QUEUE_X
        for kind in ("street","house"):
            scene=build_set(kind,False,"rich")
            lo,hi=bounds(scene.vehicle)
            self.assertGreaterEqual(lo[2],FRONT_LANE-LANE_WIDTH/2)
            self.assertLessEqual(hi[2],ROAD_MAX)
            self.assertAlmostEqual(lo[1],-4.)
            self.assertGreater(scene.slots[0][2]-ROAD_MAX,95.)
            self.assertTrue(set(map(id,scene.vehicle)).issubset(set(map(id,scene.objects))))
            self.assertEqual((ROAD_MIN,ROAD_MAX),bands(kind)[2][:2])
        lo,hi=bounds(car((0,0,0),metric=True))
        self.assertGreater(min(np.diff(QUEUE_X)),hi[0]-lo[0]+75.)

    def test_metric_camera_reduces_foreground_exaggeration(self):
        from engine.production.brick_perspective import lens,screen_points
        old=lens((0,0,0),1.,540)
        new=lens((0,0,0),1.,540,focal_ratio=3.)
        v=np.array([[-50.,0.,0.],[50.,0.,0.],[-50.,0.,-400.],[50.,0.,-400.]])
        def ratios(cam):
            x=screen_points(v,1.,270,480,cam)
            return (x[1,0]-x[0,0])/(x[3,0]-x[2,0])
        self.assertLess(ratios(new),ratios(old))
        self.assertGreater(ratios(new),1.)
        # Equal-depth geometry must project in exact physical ratios.
        v=np.array([[0,0,0],[0,200,0],[0,240,0],[0,640,0]],dtype=float)
        y=screen_points(v,1.,270,480,new)[:,1]
        self.assertAlmostEqual((y[0]-y[2])/(y[0]-y[1]),1.2)
        self.assertAlmostEqual((y[0]-y[3])/(y[0]-y[1]),3.2)

    def test_wide_road_crossing_spans_both_lanes(self):
        from engine.production.brick_scale import bounds,ROAD_MIN,ROAD_MAX
        s=build_set("street",False,"rich")
        stripes=[m for m in s.ground if m.color=="#e2e0cd"]
        lo,hi=bounds(stripes)
        self.assertGreaterEqual(lo[2],ROAD_MIN)
        self.assertLessEqual(hi[2],ROAD_MAX)
        self.assertGreater(hi[2]-lo[2],(ROAD_MAX-ROAD_MIN)*.9)
