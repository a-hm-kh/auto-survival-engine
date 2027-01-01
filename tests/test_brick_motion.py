import math
import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
from engine.production.brick_motion import *
from engine.production.brick_character import model,arm_pose
from engine.production.brick_world import static_world_frame,build_set
from engine.production.video_export import production_frame_schedule
from engine.production.raster_renderer import render_scene_png

class BrickMotionTests(unittest.TestCase):
    def test_bounded_paths_and_camera(self):
        s={"duration_seconds":2.,"brick_animation":True}
        a,angle=walking_slot((0.,1.,205.),s,0.,"street",1,"walk")
        b,_=walking_slot((0.,1.,205.),s,2.,"street",1,"walk")
        self.assertEqual((a[1],a[2]),(b[1],b[2]))
        self.assertAlmostEqual(b[0]-a[0],120.)
        self.assertAlmostEqual(angle,math.pi/2)
        self.assertEqual(traffic_offset(s,99),210.)
        k,r,t=camera_adjust(1.,np.eye(3),(0,0,0),s,2.,"push_in")
        self.assertAlmostEqual(k,1.2)
        self.assertEqual(walking_slot((0,1,205),s,1,"street",2,"walk")[0],(0,1,205))

    def test_motion_settings_and_frame_sampling(self):
        self.assertEqual(production_frame_schedule({"style_mode":"brick_world"},2.,30),([(0.,2.)],False))
        s={"style_mode":"brick_world","brick_animation":True,"characters":["Mira"],"action":"Mira walks"}
        schedule,moving=production_frame_schedule(s,1.05,30,12)
        self.assertTrue(moving)
        self.assertEqual(len(schedule),13)
        self.assertAlmostEqual(sum(d for _,d in schedule),1.05)
        with self.assertRaises(ValueError):options({"brick_traffic":True})
        with self.assertRaises(ValueError):options({"brick_animation":True,"brick_prop":"invalid"})

    def test_animated_legs_ground_and_prop_attachment(self):
        for t in np.linspace(0,1,9):
            meshes=model("Mira","happy","walk",t,animated=True)
            self.assertAlmostEqual(min(m.vertices[:,1].min() for m in meshes),0.,places=6)
        a,e,w,r,l,_=arm_pose(1,"carry",.2)
        for p in ("book","phone","briefcase"):
            parts=hand_prop(p,w,l)
            points=np.concatenate([m.vertices for m in parts])
            local=(points-w)@l
            self.assertLess(local[:,1].min(),-25.)
            self.assertGreater(local[:,1].max(),-18.)
            self.assertTrue(np.isfinite(points).all())

    def test_traffic_vehicle_is_separate_from_static_geometry(self):
        for kind in ("street","house"):
            s=build_set(kind)
            self.assertTrue(s.vehicle)
            self.assertTrue(set(map(id,s.vehicle)).issubset(set(map(id,s.objects))))
        self.assertFalse(build_set("office").vehicle)

    def test_actual_animation_frames_and_static_cache(self):
        static_world_frame.cache_clear()
        s={"style_mode":"brick_world","brick_animation":True,"setting":"A garden park",
           "characters":["Mira"],"action":"Mira walks","duration_seconds":2.}
        with tempfile.TemporaryDirectory() as temp:
            a=render_scene_png(s,Path(temp)/"a.png",width=320,height=480,time_seconds=0.)
            b=render_scene_png(s,Path(temp)/"b.png",width=320,height=480,time_seconds=.6)
            self.assertNotEqual(a.read_bytes(),b.read_bytes())
            self.assertEqual(static_world_frame.cache_info().misses,1)
            self.assertGreaterEqual(static_world_frame.cache_info().hits,1)
        static_world_frame.cache_clear()

    def test_full_rate_default_and_global_integer_clock(self):
        from engine.production.video_export import output_frame_plan
        a={"style_mode":"brick_world","brick_animation":True,"characters":["Mira"],
           "action":"Mira waves","duration_seconds":1.05}
        schedule,moving=production_frame_schedule(a,1.05,30)
        self.assertTrue(moving)
        self.assertEqual(len(schedule),32)
        b={**a,"duration_seconds":.95}
        plan=list(output_frame_plan([a,b],30))
        self.assertEqual(len(plan),60)
        self.assertEqual(len(set(plan)),60)
        self.assertEqual(plan[32][0],1)
        self.assertAlmostEqual(plan[32][1],32/30-1.05)
        self.assertEqual(len(list(output_frame_plan([a,b],60))),120)
        self.assertLess(len(set(output_frame_plan([a,b],30,10))),60)

    def test_real_uniform_export_at_30_and_60_fps(self):
        import shutil,subprocess,json,wave
        from unittest.mock import patch
        from engine.production.video_export import assemble_video
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("FFmpeg and FFprobe required")
        with tempfile.TemporaryDirectory() as tmp:
            audio=Path(tmp)/"test.wav"
            with wave.open(str(audio),"wb") as f:
                f.setnchannels(1);f.setsampwidth(2);f.setframerate(16000)
                f.writeframes(b"\x00\x00"*8000)
            scene={"duration_seconds":.5,"narration":"test","characters":["Mira"],
                   "action":"Mira waves"}
            blueprint={"style_mode":"brick_world","brick_animation":True,"scenes":[scene]}
            def frame(scene,path,*,width,height,time_seconds):
                from PIL import Image,ImageDraw
                im=Image.new("RGB",(width,height),"#eeeee0")
                x=int(time_seconds*400)
                ImageDraw.Draw(im).rectangle((x,60,x+50,150),fill="#cc3322")
                im.save(path)
                return path
            for fps in (30,60):
                out=Path(tmp)/f"{fps}.mp4"
                with patch("engine.production.video_export.render_scene_png",side_effect=frame):
                    result=assemble_video(blueprint,audio,out,fps=fps,render_size=(320,320))
                self.assertEqual(result["rendered_frames"],fps//2)
                self.assertEqual(result["submitted_frames"],fps//2)
                probe=json.loads(subprocess.check_output(["ffprobe","-v","error","-select_streams","v:0",
                    "-show_entries","stream=avg_frame_rate,nb_frames","-of","json",str(out)],text=True))
                stream=probe["streams"][0]
                self.assertEqual(stream["avg_frame_rate"],f"{fps}/1")
                self.assertEqual(int(stream["nb_frames"]),fps//2)
