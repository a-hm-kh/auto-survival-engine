import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from engine.production.cartoon_renderer import render_cartoon_scene
from engine.production.raster_renderer import render_scene_png


class CartoonRendererTests(unittest.TestCase):
    def test_renders_vertical_cartoon_at_requested_resolution(self):
        scene = {
            "visual_type": "illustration",
            "visual_intent": "Two friends discuss a surprising discovery in a living room.",
            "setting": "A warm living room with a window.",
            "action": "One friend points toward the table and explains the discovery.",
            "characters": ["Alex", "Sam"],
            "props": ["table", "book"],
            "on_screen_text": "A SURPRISING DISCOVERY",
        }
        with tempfile.TemporaryDirectory() as temp:
            path = render_cartoon_scene(scene, Path(temp) / "scene.png",
                                        width=540, height=960)
            with Image.open(path) as image:
                self.assertEqual(image.size, (540, 960))
                self.assertEqual(image.mode, "RGB")
                self.assertGreater(len(image.getcolors(540 * 960) or []), 30)

    def test_character_scene_uses_cartoon_renderer_through_video_pipeline(self):
        scene = {
            "visual_type": "stickman",
            "visual_intent": "A person waves hello outdoors.",
            "setting": "A sunny park.",
            "action": "The person waves to a friend.",
            "characters": ["Person", "Friend"],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = render_scene_png(scene, Path(temp) / "pipeline.png",
                                    width=360, height=640)
            with Image.open(path) as image:
                self.assertEqual(image.size, (360, 640))
                self.assertGreater(len(image.getcolors(360 * 640) or []), 30)

    def test_renderer_is_deterministic_for_same_scene(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A small office.",
            "action": "A colleague explains a plan.",
            "characters": ["Mira", "Noah"],
            "on_screen_text": "THE PLAN",
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "first.png",
                                         width=360, height=640)
            second = render_cartoon_scene(scene, Path(temp) / "second.png",
                                          width=360, height=640)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNone(ImageChops.difference(a, b).getbbox())


    def test_camera_and_composition_change_rendered_frame(self):
        base = {
            "visual_type": "illustration",
            "setting": "A quiet park beside a path.",
            "action": "A traveler explains the route.",
            "characters": ["Traveler"],
            "camera": "wide",
            "composition": "character on the left",
        }
        close = {**base, "camera": "close_up", "composition": "character on the right"}
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(base, Path(temp) / "wide.png", width=360, height=640)
            second = render_cartoon_scene(close, Path(temp) / "close.png", width=360, height=640)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_explicit_props_change_rendered_frame(self):
        base = {
            "visual_type": "illustration",
            "setting": "A person works in a small office.",
            "action": "A person studies a plan.",
            "characters": ["Mira"],
        }
        with_props = {**base, "props": ["desk", "laptop", "book", "phone"]}
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(base, Path(temp) / "plain.png", width=360, height=640)
            second = render_cartoon_scene(with_props, Path(temp) / "props.png", width=360, height=640)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_wave_and_point_actions_have_distinct_character_poses(self):
        base = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "characters": ["Alex"],
            "camera": "medium",
        }
        waving = {**base, "action": "Alex waves hello."}
        pointing = {**base, "action": "Alex points toward a sign."}
        with tempfile.TemporaryDirectory() as temp:
            wave_path = render_cartoon_scene(waving, Path(temp) / "wave.png", width=360, height=640)
            point_path = render_cartoon_scene(pointing, Path(temp) / "point.png", width=360, height=640)
            with Image.open(wave_path) as a, Image.open(point_path) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_motion_hint_changes_expression_or_pose(self):
        base = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "A person stands beside a path.",
            "characters": ["Alex"],
        }
        moving = {**base, "motion": "Alex raises a hand and waves to a passing friend."}
        still = {**base, "motion": "Alex remains still and watches the path."}
        with tempfile.TemporaryDirectory() as temp:
            moving_path = render_cartoon_scene(moving, Path(temp) / "moving.png", width=360, height=640)
            still_path = render_cartoon_scene(still, Path(temp) / "still.png", width=360, height=640)
            with Image.open(moving_path) as a, Image.open(still_path) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_wave_pose_changes_over_time(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "Alex waves hello.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "t0.png",
                                         width=360, height=640, time_seconds=0.0)
            second = render_cartoon_scene(scene, Path(temp) / "t1.png",
                                          width=360, height=640, time_seconds=0.25)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())



    def test_nodding_motion_changes_head_position_over_time(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "Alex agrees.",
            "motion": "Alex nods in agreement.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "nod0.png",
                                         width=360, height=640, time_seconds=0.0)
            second = render_cartoon_scene(scene, Path(temp) / "nod1.png",
                                          width=360, height=640, time_seconds=0.25)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_breathing_motion_changes_upper_body_over_time(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A quiet room.",
            "action": "Alex waits calmly.",
            "motion": "Alex breathes gently.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "breath0.png",
                                         width=360, height=640, time_seconds=0.0)
            second = render_cartoon_scene(scene, Path(temp) / "breath1.png",
                                          width=360, height=640, time_seconds=0.45)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_character_blinks_at_a_repeatable_time_interval(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "Alex stands and smiles.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            open_path = render_cartoon_scene(
                scene, Path(temp) / "open.png", width=360, height=640, time_seconds=2.0
            )
            blink_path = render_cartoon_scene(
                scene, Path(temp) / "blink.png", width=360, height=640, time_seconds=2.9
            )
            with Image.open(open_path) as a, Image.open(blink_path) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_layout_keeps_pose_envelopes_separate_from_foreground(self):
        from engine.production.cartoon_renderer import _scene_layout
        for width, height in ((540,960),(960,540),(320,240)):
            for count in (1,2,3,4,8):
                for camera in ("wide","medium","close_up"):
                    for gesture in ("rest","wave","point","talk"):
                        actors, props = _scene_layout(width,height,["A"]*count,camera,
                                                     "left",gesture,["table","box"],True)
                        self.assertEqual(len(actors),count)
                        last=0
                        for actor in actors:
                            x0,y0,x1,y1=actor["bounds"]
                            self.assertGreaterEqual(x0,last)
                            self.assertLessEqual(x1,width)
                            self.assertGreaterEqual(y0,0)
                            self.assertLess(y1,props[1])
                            last=x1

    def test_close_reaction_holds_phone_and_frames_upper_body(self):
        from engine.production.cartoon_renderer import _scene_layout
        actors, props = _scene_layout(540,960,["Jordan"],"close_up","right",
                                      "rest",["phone"])
        self.assertIsNone(props)
        self.assertTrue(actors[0]["held_phone"])
        self.assertGreater(actors[0]["floor"],960)
        self.assertGreaterEqual(actors[0]["bounds"][1],0)

    def test_box_and_book_are_rendered_only_in_foreground_region(self):
        from engine.production.cartoon_renderer import _scene_layout
        scene={"characters":["Mira","Noah"],"action":"Mira points at the box.",
               "setting":"A warm room.","camera":"medium","props":["table","box"]}
        with tempfile.TemporaryDirectory() as temp:
            a=render_cartoon_scene(scene,Path(temp)/"box.png",width=360,height=640)
            b=render_cartoon_scene({**scene,"props":["table","book"]},
                                   Path(temp)/"book.png",width=360,height=640)
            with Image.open(a) as first, Image.open(b) as second:
                diff=ImageChops.difference(first,second).getbbox()
                self.assertIsNotNone(diff)
                _,bounds=_scene_layout(360,640,scene["characters"],"medium","",
                                       "point",["table","box"],interaction=True)
                self.assertGreaterEqual(diff[1],int(bounds[1])-3)

    def test_interactive_table_is_between_protected_body_areas(self):
        from engine.production.cartoon_renderer import _scene_layout
        for width,height in ((540,960),(960,540),(320,240)):
            actors,bounds=_scene_layout(width,height,["Mira","Noah"],"medium","center",
                                       "point",["table","book"],True,interaction=True)
            left,right=actors
            s=left["scale"]
            self.assertTrue(left["point_down"])
            self.assertFalse(right["point_down"])
            self.assertGreater(bounds[0],left["cx"]+67*s)
            self.assertLess(bounds[2],right["cx"]-67*s)
            self.assertGreater(bounds[2],bounds[0])
            self.assertGreater(bounds[1],left["floor"]-200*s)
            self.assertLessEqual(bounds[3],height)

    def test_city_antennae_attach_to_actual_rooftops(self):
        from engine.production.cartoon_renderer import _background
        for width,height in ((540,960),(960,540)):
            image=Image.new("RGB",(width,height))
            _background(image,"A city street.","environment")
            horizon=int(height*.72)
            for x,bw,bh in ((.18,.22,.54),(.61,.20,.60)):
                xx=(int(width*x)+int(width*(x+bw)))//2
                roof=int(horizon*(1-bh))
                antenna=(113,137,146)
                # The vertical mast must touch and extend into the roof.
                self.assertEqual(image.getpixel((xx,roof-1)),antenna)
                self.assertEqual(image.getpixel((xx,roof+1)),antenna)
                self.assertNotEqual(image.getpixel((xx,roof+int(height*.02))),antenna)

    def test_character_design_is_stable_and_varied(self):
        from engine.production.cartoon_renderer import _identity
        names=["Alex","Mira","Noah","Jordan","Taylor","Kim","Riley","Sam"]
        identities=[_identity(n) for n in names]
        self.assertEqual(identities,[_identity(n) for n in names])
        for key in ("garment","build","iris","nose","pants"):
            self.assertGreater(len({i[key] for i in identities}),1)
        self.assertEqual(len({tuple(i.items()) for i in identities}),len(names))

    def test_walk_cycle_plants_one_foot_and_swaps_the_raised_foot(self):
        from engine.production.cartoon_renderer import _walking_pose
        a,b=_walking_pose(0),_walking_pose(.4)
        self.assertNotEqual(a,b)
        self.assertGreater(a[0][2],0)
        self.assertGreater(b[1][2],0)
        for i in range(40):
            pose=_walking_pose(i/40)
            self.assertEqual(min(x[2] for x in pose),0)
            self.assertTrue(all(abs(x[1])+25<=100 for x in pose))

    def test_named_actor_preserves_cast_order_and_faces_listener(self):
        from engine.production.cartoon_renderer import _scene_performance, _scene_layout
        names=["Mira","Noah"]
        active,mood,pose=_scene_performance({"action":"Noah points at the book."},names)
        self.assertEqual((active,pose),(1,"point"))
        actors,bounds=_scene_layout(540,960,names,"medium","center",pose,
                                   ["table","book"],interaction=True,active_index=active)
        self.assertEqual([x["gesture"] for x in actors],["rest","point"])
        self.assertEqual([x["facing"] for x in actors],[1,-1])
        self.assertTrue(actors[1]["point_down"])

    def test_walk_animation_through_environment_export(self):
        from engine.production.cartoon_renderer import scene_has_cartoon_motion
        scene={"visual_type":"environment","setting":"A city street.",
               "action":"Alex walks along the pavement.","characters":["Alex"]}
        self.assertTrue(scene_has_cartoon_motion(scene))
        self.assertTrue(scene_has_cartoon_motion({"action":"Alex talks to Mira."}))
        self.assertFalse(scene_has_cartoon_motion({"action":"A quiet sidewalk."}))
        with tempfile.TemporaryDirectory() as temp:
            a=render_scene_png(scene,Path(temp)/"step1.png",width=360,height=640,time_seconds=0)
            b=render_scene_png(scene,Path(temp)/"step2.png",width=360,height=640,time_seconds=.4)
            direct=render_cartoon_scene(scene,Path(temp)/"direct.png",width=360,height=640)
            with Image.open(a) as first, Image.open(b) as second, Image.open(direct) as preview:
                self.assertIsNotNone(ImageChops.difference(first,second).getbbox())
                self.assertIsNone(ImageChops.difference(first,preview).getbbox())

    def test_portrait_ensemble_separates_faces_and_keeps_lead_in_front(self):
        from engine.production.cartoon_renderer import _scene_layout
        for count in (4,5,6):
            for width,height in ((360,640),(540,960),(1080,1920)):
                actors,props=_scene_layout(width,height,["A"]*count,"medium","center",
                                           "talk",[],active_index=count-1)
                self.assertIsNone(props)
                self.assertEqual(len(actors),count)
                rear=[a for a in actors if a["depth"]==0]
                front=[a for a in actors if a["depth"]==1]
                self.assertTrue(rear and front)
                self.assertEqual(actors[-1]["depth"],1)
                self.assertGreater(min(a["bounds"][1] for a in front),
                                   max(a["floor"]-266*a["scale"] for a in rear))
                for row in (rear,front):
                    ordered=sorted(row,key=lambda a:a["bounds"][0])
                    for left,right in zip(ordered,ordered[1:]):
                        self.assertLessEqual(left["bounds"][2],right["bounds"][0])

    def test_group_table_is_grounded_below_faces_and_hands(self):
        from engine.production.cartoon_renderer import _scene_layout
        for width,height in ((540,960),(960,540)):
            actors,bounds=_scene_layout(width,height,["A","B","C"],"medium","center",
                                        "point",["table","book","laptop","box"],interaction=True)
            active=actors[0]
            self.assertTrue(active["point_down"])
            self.assertGreater(bounds[1],active["floor"]-170*active["scale"])
            self.assertGreater(bounds[1],max(a["floor"]-240*a["scale"] for a in actors))
            self.assertLessEqual(bounds[3],height)

    def test_camera_elevation_moves_ground_plane(self):
        from engine.production.cartoon_renderer import _scene_layout
        high,_=_scene_layout(540,960,["A"],"high_angle","center","rest",[])
        low,_=_scene_layout(540,960,["A"],"low_angle","center","rest",[])
        self.assertGreater(low[0]["floor"],high[0]["floor"])
        self.assertGreater(low[0]["scale"],high[0]["scale"])

    def test_environment_preview_and_video_share_character_free_artwork(self):
        from engine.production.scene_renderer import render_storyboard
        scene={"scene_id":"coast","visual_type":"environment","setting":"A sunny beach.",
               "visual_intent":"A quiet coast.","characters":[]}
        with tempfile.TemporaryDirectory() as temp:
            temp=Path(temp)
            preview=render_storyboard({"scenes":[scene]},temp/"preview",width=360,height=640)[0]
            video=render_scene_png(scene,temp/"video.png",width=360,height=640)
            with_actor=render_scene_png({**scene,"characters":["Alex"]},temp/"actor.png",width=360,height=640)
            with Image.open(preview) as a,Image.open(video) as b,Image.open(with_actor) as c:
                self.assertIsNone(ImageChops.difference(a,b).getbbox())
                self.assertIsNotNone(ImageChops.difference(a,c).getbbox())

    def test_settings_and_time_of_day_have_distinct_artwork(self):
        from engine.production.cartoon_renderer import _background
        from engine.production.cartoon_sets import setting_kind,sky_palette
        self.assertEqual(setting_kind("quiet office"),"indoor")
        self.assertEqual(setting_kind("coastal beach"),"coast")
        self.assertEqual(setting_kind("mountain forest"),"outdoor")
        self.assertEqual(sky_palette("city at night")[2],"night")
        settings=["office","workshop room","living room","city street",
                  "city street at night","coastal beach","mountain forest"]
        images=[]
        for setting in settings:
            im=Image.new("RGB",(360,640))
            _background(im,setting,"environment")
            images.append(im.tobytes())
        self.assertEqual(len(set(images)),len(settings))

    def test_scene_lighting_preserves_identity_and_changes_colours(self):
        from engine.production.cartoon_renderer import _identity,_lit_palette
        identity=_identity("Ava")
        self.assertEqual(identity,_lit_palette(identity,"day"))
        night=_lit_palette(identity,"night")
        dusk=_lit_palette(identity,"dusk")
        for key in ("skin","shirt","hair","pants"):
            self.assertNotEqual(night[key],identity[key])
            self.assertNotEqual(dusk[key],identity[key])
        for key in ("garment","outerwear","hair_length","glasses","face"):
            self.assertEqual(night[key],identity[key])
        self.assertEqual(_identity("Ava"),identity)

    def test_caption_wraps_long_text_within_measured_width(self):
        from engine.production.cartoon_renderer import _caption_layout
        from PIL import ImageDraw
        draw=ImageDraw.Draw(Image.new("RGB",(540,960)))
        for text in ("An unexpected discovery changes the entire course of the story",
                     "SupercalifragilisticexpialidociousSupercalifragilisticexpialidocious"):
            rows,font,line_height=_caption_layout(draw,text,380,90,25)
            self.assertTrue(rows)
            self.assertLessEqual(len(rows),2)
            for row in rows:
                box=draw.textbbox((0,0),row,font=font)
                self.assertLessEqual(box[2]-box[0],380)

    def test_medium_phone_is_held_without_adding_foreground_table(self):
        from engine.production.cartoon_renderer import _scene_layout
        actors,bounds=_scene_layout(540,960,["Sam"],"medium","center","rest",["phone"],
                                    hold_phone=True)
        self.assertTrue(actors[0]["held_phone"])
        self.assertIsNone(bounds)
        self.assertLess(actors[0]["floor"],960)

    def test_character_variants_render_on_portrait_and_landscape(self):
        scene={"characters":["Ava","Jordan"],"setting":"A city street at night.",
               "action":"Jordan talks to Ava.","on_screen_text":"A late conversation"}
        with tempfile.TemporaryDirectory() as temp:
            for width,height in ((360,640),(640,360)):
                path=render_cartoon_scene(scene,Path(temp)/f"{width}.png",width=width,height=height,
                                          time_seconds=.3)
                with Image.open(path) as im:
                    self.assertEqual(im.size,(width,height))
                    self.assertEqual(im.mode,"RGB")

    def test_actual_actor_pixels_fit_pose_envelopes(self):
        from engine.production.cartoon_renderer import _scene_layout,_draw_character
        from PIL import ImageDraw
        width,height=360,640
        background=Image.new("RGB",(width,height),"#ece3cd")
        for name in ("Alex","Jordan","Ava","Noah","Sam","Taylor"):
            for pose in ("rest","wave","point","talk","walk","think"):
                actors,_=_scene_layout(width,height,[name],"medium","center",pose,[])
                actor=actors[0]
                for phase in (0,.22,.4,2.9):
                    image=background.copy()
                    draw=ImageDraw.Draw(image,"RGBA")
                    _draw_character(draw,actor["cx"],actor["floor"],actor["scale"],
                                    name,"happy",pose,phase,"nod and breathe",0,
                                    actor["facing"],False,False,"day",True)
                    box=ImageChops.difference(background,image).getbbox()
                    self.assertIsNotNone(box)
                    expected=actor["bounds"]
                    self.assertGreaterEqual(box[0],expected[0]-2,(name,pose,phase,box,expected))
                    self.assertGreaterEqual(box[1],expected[1]-2,(name,pose,phase,box,expected))
                    self.assertLessEqual(box[2],expected[2]+2,(name,pose,phase,box,expected))
                    self.assertLessEqual(box[3],expected[3]+2,(name,pose,phase,box,expected))

    def test_city_uses_plaza_or_pavement_for_actual_foot_sweep(self):
        from engine.production.cartoon_renderer import _scene_layout,_city_ground_mode
        width,height=540,960
        self.assertEqual(_city_ground_mode([],width),"road")
        for side in ("left","right"):
            actors,_=_scene_layout(width,height,["A"],"wide",side,"walk",[])
            mode=_city_ground_mode(actors,width)
            self.assertIn(mode,("road_right" if side=="left" else "road_left","plaza"))
            a=actors[0]
            if mode=="road_right":
                self.assertLessEqual(a["cx"]+82*a["scale"],width*.58)
            elif mode=="road_left":
                self.assertGreaterEqual(a["cx"]-82*a["scale"],width*.42)
        group,_=_scene_layout(width,height,["A","B","C","D"],"wide","center","wave",[])
        self.assertEqual(_city_ground_mode(group,width),"plaza")

    def test_phone_pose_has_ground_contact_shadow(self):
        from engine.production.cartoon_renderer import _scene_layout,_draw_character
        from PIL import ImageDraw
        w,h=540,960
        actors,_=_scene_layout(w,h,["Sam"],"medium","center","rest",["phone"],hold_phone=True)
        a=actors[0]
        background=Image.new("RGB",(w,h),"#d2b798")
        im=background.copy()
        _draw_character(ImageDraw.Draw(im,"RGBA"),a["cx"],a["floor"],a["scale"],
                        "Sam","neutral","rest",0,"",0,a["facing"],True)
        x=round(a["cx"]); y=round(a["floor"]+5*a["scale"])
        self.assertNotEqual(im.getpixel((x,y)),background.getpixel((x,y)))

    def test_face_identity_has_distinct_anatomical_variants(self):
        from engine.production.cartoon_renderer import _identity
        identities=[_identity(n) for n in ("Alex","Ava","Mira","Noah","Sam","Taylor","Jordan","Kim")]
        for key in ("eye_shape","jaw_shape","mouth_width"):
            self.assertGreater(len({i[key] for i in identities}),1)
        self.assertEqual(_identity("Alex"),identities[0])

    def test_tapered_limbs_and_wave_hands_have_visible_motion(self):
        scene={"characters":["Ava"],"setting":"A bright studio room.",
               "action":"Ava waves hello.","camera":"medium"}
        with tempfile.TemporaryDirectory() as temp:
            a=render_cartoon_scene(scene,Path(temp)/"a.png",width=360,height=640,time_seconds=0)
            b=render_cartoon_scene(scene,Path(temp)/"b.png",width=360,height=640,time_seconds=.22)
            with Image.open(a) as first,Image.open(b) as second:
                self.assertIsNotNone(ImageChops.difference(first,second).getbbox())

    def test_wardrobe_and_hair_are_stable_across_lighting(self):
        from engine.production.cartoon_renderer import _identity,_lit_palette
        for name in ("Ava","Sam","Jordan","Taylor","Mira","Alex"):
            identity=_identity(name)
            for lighting in ("day","dusk","night"):
                lit=_lit_palette(identity,lighting)
                for key in ("outerwear","hair_length","hair_style","eye_shape","jaw_shape"):
                    self.assertEqual(lit[key],identity[key])

    def test_explicit_emotion_overrides_story_event_and_speaker_action(self):
        from engine.production.cartoon_renderer import _scene_performance
        for mood,text in (("happy","Ava smiles after discovering a secret."),
                          ("sad","Ava talks sadly about a discovery."),
                          ("angry","Ava is angry about the surprising news."),
                          ("worried","Ava is worried after discovering a message.")):
            self.assertEqual(_scene_performance({"action":text},["Ava"])[1],mood)

    def test_building_planes_share_roof_and_wall_edges(self):
        from engine.production.cartoon_architecture import building_geometry
        geo=building_geometry(10,20,70,180,16)
        self.assertEqual(geo["front"][1],geo["side"][0])
        self.assertEqual(geo["front"][1],geo["roof"][3])
        self.assertEqual(geo["side"][1],geo["roof"][2])
        self.assertEqual(geo["front"][2],geo["side"][3])
        self.assertGreater(geo["side"][1][0],geo["front"][1][0])
        self.assertLess(geo["roof"][1][1],geo["front"][0][1])

    def test_architecture_styles_produce_distinct_building_artwork(self):
        from engine.production.cartoon_architecture import architecture_style
        from engine.production.cartoon_sets import draw_background
        scenes=("modern city street","historic old town street","residential village",
                "industrial warehouse district")
        self.assertEqual([architecture_style(s) for s in scenes],
                         ["modern","historic","residential","industrial"])
        frames=[]
        for s in scenes:
            im=Image.new("RGB",(360,640))
            self.assertEqual(draw_background(im,s,"environment"),"city")
            frames.append(im.tobytes())
        self.assertEqual(len(set(frames)),len(scenes))

    def test_room_types_and_night_render_distinct_materials(self):
        from engine.production.cartoon_sets import draw_background
        names=("living room","office","workshop room","kitchen","bedroom","classroom","living room at night")
        for width,height in ((360,640),(640,360)):
            frames=[]
            for name in names:
                im=Image.new("RGB",(width,height))
                self.assertEqual(draw_background(im,name,"illustration"),"indoor")
                frames.append(im.tobytes())
            self.assertEqual(len(set(frames)),len(names))

    def test_nature_biomes_are_deterministic_and_distinct(self):
        from engine.production.cartoon_sets import draw_background
        settings=("sunny park","mountain forest","winter forest","autumn garden","desert dunes")
        for size in ((360,640),(640,360)):
            frames=[]
            for setting in settings:
                a=Image.new("RGB",size); b=Image.new("RGB",size)
                draw_background(a,setting,"environment")
                draw_background(b,setting,"environment")
                self.assertEqual(a.tobytes(),b.tobytes())
                frames.append(a.tobytes())
            self.assertEqual(len(set(frames)),len(settings))

    def test_low_rise_district_does_not_reuse_distant_skyscrapers(self):
        from engine.production.cartoon_sets import draw_background
        a=Image.new("RGB",(360,640)); b=Image.new("RGB",a.size)
        draw_background(a,"modern city street","environment")
        draw_background(b,"residential village","environment")
        # The modern distant tower occupies this sky region; a low-rise village does not.
        self.assertNotEqual(a.getpixel((100,170)),b.getpixel((100,170)))

    def test_story_specific_landmarks_and_maritime_assets_have_distinct_pixels(self):
        from engine.production.cartoon_sets import draw_background
        for base,intent in (("historic town","Eiffel Tower"),
                            ("mountain hill","castle"),
                            ("coastal harbor","sailing ship"),
                            ("coastal harbor","lighthouse"),
                            ("coastal harbor","stone bridge")):
            for size in ((360,640),(640,360)):
                a=Image.new("RGB",size); b=Image.new("RGB",size)
                draw_background(a,base,"environment")
                draw_background(b,base,"environment",visual_intent=intent)
                self.assertIsNotNone(ImageChops.difference(a,b).getbbox())

    def test_new_props_are_grounded_and_weather_preserves_determinism(self):
        from engine.production.cartoon_renderer import _prop_kinds,_scene_props
        from PIL import ImageDraw
        self.assertEqual(_prop_kinds(["cup","bottle","desk lamp","backpack","chair"]),
                         ["table","cup","bottle","lamp","bag","chair"])
        bounds=(36,480,324,620)
        base=Image.new("RGB",(360,640),"#ded4c2")
        for kinds in (["chair"],["bag"],["table","cup","bottle","lamp"],["table","book","chair","bag"]):
            day=base.copy(); night=base.copy()
            _scene_props(ImageDraw.Draw(day,"RGBA"),kinds,bounds,lighting="day")
            _scene_props(ImageDraw.Draw(night,"RGBA"),kinds,bounds,lighting="night")
            box=ImageChops.difference(base,day).getbbox()
            self.assertIsNotNone(box)
            self.assertGreaterEqual(box[0],bounds[0]-2)
            self.assertGreaterEqual(box[1],bounds[1]-2)
            self.assertLessEqual(box[2],bounds[2]+2)
            self.assertLessEqual(box[3],bounds[3]+2)
            self.assertIsNotNone(ImageChops.difference(day,night).getbbox())
        from engine.production.cartoon_sets import draw_background
        a=Image.new("RGB",(360,640)); b=Image.new("RGB",a.size); c=Image.new("RGB",a.size)
        draw_background(a,"rainy city street","environment")
        draw_background(b,"rainy city street","environment")
        draw_background(c,"city street","environment")
        self.assertEqual(a.tobytes(),b.tobytes())
        self.assertNotEqual(a.tobytes(),c.tobytes())

    def test_explicit_plaza_and_lighthouse_have_grounded_geometry(self):
        from engine.production.cartoon_renderer import _city_ground_mode
        from engine.production.cartoon_landmarks import lighthouse
        from PIL import ImageDraw
        self.assertEqual(_city_ground_mode([],540,"historic town plaza"),"plaza")
        self.assertEqual(_city_ground_mode([],540,"city street"),"road")
        w,h=540,960; shore=h*.72
        base=Image.new("RGB",(w,h),"#547f91")
        ImageDraw.Draw(base).rectangle((0,shore,w,h),fill="#d9be98")
        im=base.copy()
        x,y=lighthouse(ImageDraw.Draw(im),w,h,shore,"day")
        self.assertGreater(y,shore)
        self.assertNotEqual(im.getpixel((round(x),round(y)-2)),base.getpixel((round(x),round(y)-2)))

    def test_two_actor_workbench_with_many_props_stays_near_the_action(self):
        from engine.production.cartoon_renderer import _scene_layout
        actors,bounds=_scene_layout(540,960,["Jordan","Mira"],"medium","center","point",
                                    ["table","book","box","laptop","cup"],interaction=True)
        self.assertTrue(actors[0]["point_down"])
        self.assertGreater(bounds[1],actors[0]["floor"]-170*actors[0]["scale"])
        self.assertLess(bounds[1],actors[0]["floor"])
        self.assertLessEqual(bounds[3],960)

    def test_anatomical_remap_has_adult_stylised_proportions(self):
        from engine.production.cartoon_anatomy import anatomical_y,body_profile
        for name in ("Alex","Ava","Jordan","Mira","Noah","Sam"):
            p=body_profile(name)
            f=lambda y: anatomical_y(y,p["head_ratio"],p["hip"])
            self.assertEqual(f(390),390)
            self.assertGreater(390/f(124),4.7)
            self.assertGreater((390-f(252))/390,.43)
            self.assertTrue(all(f(y)<f(y+1) for y in range(-20,410)))
            self.assertLess(f(124),f(150))

    def test_body_profiles_change_widths_without_expanding_collision_envelopes(self):
        from engine.production.cartoon_anatomy import body_profile,body_x
        profiles=[body_profile(n) for n in ("Alex","Ava","Noah","Sam","Mira","Jordan","Taylor")]
        for key in ("waist","shoulder","leg_width","stance"):
            self.assertGreater(len({p[key] for p in profiles}),1)
        for p in profiles:
            for x in (-80,80):
                for y in (150,200,252):
                    self.assertLessEqual(abs(body_x(x,y,"torso",p)),abs(x))

    def test_same_ground_cast_has_stable_distinct_stature(self):
        from engine.production.cartoon_anatomy import stature_factors
        from engine.production.cartoon_renderer import _scene_layout
        names=["Alex","Ava","Mira"]
        factors=stature_factors(names)
        self.assertGreater(len(set(factors)),1)
        for w,h in ((360,640),(960,540)):
            actors,_=_scene_layout(w,h,names,"medium","center","rest",[])
            self.assertEqual(len({a["floor"] for a in actors}),1)
            base=actors[0]["scale"]/factors[0]
            for a,factor in zip(actors,factors):
                self.assertAlmostEqual(a["scale"]/factor,base)
            for a,b in zip(actors,actors[1:]):
                self.assertLessEqual(a["bounds"][2],b["bounds"][0]+.001)

    def test_gait_keeps_foot_contact_after_anatomical_projection(self):
        from engine.production.cartoon_anatomy import anatomical_y,gait
        for i in range(80):
            pose=gait(i/100)
            soles=[anatomical_y(390-lift) for _,_,lift in pose]
            self.assertEqual(max(soles),390)
            self.assertTrue(all(360<y<=390 for y in soles))

    def test_perspective_staging_separates_stature_from_depth_and_ground(self):
        from engine.production.cartoon_renderer import _scene_layout
        from engine.production.cartoon_cinema import camera_geometry
        for w,h in ((540,960),(960,540)):
            actors,_=_scene_layout(w,h,["Alex","Mira","Noah"],"medium",
                                  "foreground and background","rest",[],active_index=1)
            horizon=actors[0]["horizon"]
            lead=actors[1]
            for a in actors:
                self.assertAlmostEqual((a["floor"]-horizon)/(a["scale"]/a["stature"]),
                                       (lead["floor"]-horizon)/(lead["scale"]/lead["stature"]))
                self.assertGreaterEqual(a["bounds"][1],0)
                self.assertLessEqual(a["bounds"][2],w)
            self.assertGreater(lead["floor"],actors[0]["floor"])
            self.assertGreater(lead["scale"]/lead["stature"],actors[0]["scale"]/actors[0]["stature"])
            g=camera_geometry(w,h,actors,"medium")
            self.assertLess(g["base"],min(a["floor"] for a in actors))

    def test_close_lenses_frame_face_more_prominently_than_medium(self):
        from engine.production.cartoon_renderer import _scene_layout
        from engine.production.cartoon_cinema import camera_name
        self.assertEqual(camera_name("Close-up"),"close_up")
        for w,h in ((540,960),(960,540)):
            medium,_=_scene_layout(w,h,["Ava"],"medium","center","rest",[])
            close,_=_scene_layout(w,h,["Ava"],"close_up","center","rest",[])
            extreme,_=_scene_layout(w,h,["Ava"],"extreme_close_up","center","rest",[])
            self.assertGreater(close[0]["scale"],medium[0]["scale"])
            self.assertGreaterEqual(extreme[0]["scale"],close[0]["scale"])
            self.assertGreater(close[0]["floor"],h)
            self.assertGreaterEqual(close[0]["bounds"][1],0)
            self.assertLess(close[0]["floor"]-300*close[0]["scale"],h*.8)

    def test_projected_ground_grid_has_common_vanishing_point(self):
        from engine.production.cartoon_cinema import ground_x,ground_rows
        p={"vx":280,"horizon":200}
        self.assertEqual(ground_x(0,200,540,960,p),280)
        self.assertEqual(ground_x(540,960,540,960,p),540)
        rows=ground_rows(470,960,200,8)
        self.assertTrue(all(a<b for a,b in zip(rows,rows[1:])))
        spacings=[b-a for a,b in zip(rows,rows[1:])]
        self.assertGreater(spacings[-1],spacings[0])

    def test_depth_of_field_keeps_ground_and_deep_focus_intact(self):
        from engine.production.cartoon_cinema import apply_background_focus
        from PIL import ImageDraw
        im=Image.new("RGB",(360,640),"#e0e0e0")
        d=ImageDraw.Draw(im)
        for x in range(0,360,12):
            d.rectangle((x,0,x+5,639),fill="#29333d")
        actors=[{"floor":530}]
        p={"base":360}
        out=apply_background_focus(im,"close_up",actors,p)
        self.assertIsNotNone(ImageChops.difference(out.crop((0,0,360,300)),im.crop((0,0,360,300))).getbbox())
        self.assertIsNone(ImageChops.difference(out.crop((0,540,360,640)),im.crop((0,540,360,640))).getbbox())
        self.assertIsNone(ImageChops.difference(im,apply_background_focus(im,"close_up",actors,p,"deep focus")).getbbox())

    def test_directional_shadow_moves_away_from_key_light(self):
        from engine.production.cartoon_cinema import draw_cast_shadow
        from PIL import ImageDraw
        base=Image.new("RGB",(360,640),"#e5d7be")
        a=base.copy(); b=base.copy()
        actor={"cx":180,"floor":500,"scale":1}
        draw_cast_shadow(ImageDraw.Draw(a,"RGBA"),actor,360,640,"room","day","light from the left")
        draw_cast_shadow(ImageDraw.Draw(b,"RGBA"),actor,360,640,"room","day","light from the right")
        left=ImageChops.difference(base,a).getbbox()
        right=ImageChops.difference(base,b).getbbox()
        self.assertGreater(left[2],right[2])
        self.assertGreater(left[0],right[0])
        self.assertLessEqual(left[1],500)

    def test_foreground_framing_never_covers_protected_actor_region(self):
        from engine.production.cartoon_cinema import add_foreground_layer
        im=Image.new("RGB",(360,640),"#c8d5be")
        a=[{"bounds":(95,70,270,575)}]
        out=add_foreground_layer(im,"sunny park","day","wide",a,None,"foreground framing")
        self.assertIsNotNone(ImageChops.difference(im,out).getbbox())
        self.assertIsNone(ImageChops.difference(im.crop((95,70,270,575)),out.crop((95,70,270,575))).getbbox())
        self.assertIsNone(ImageChops.difference(im,add_foreground_layer(im,"sunny park","day","wide",a,None,"center")).getbbox())

    def test_a1_shoulder_and_torso_measurements_are_bounded(self):
        from engine.production.cartoon_anatomy import torso_dimensions,body_profile,body_x
        for n in ("Alex","Ava","Mira","Sam","Noah","Jordan"):
            p=body_profile(n)
            for build in (.90,1,1.10):
                d=torso_dimensions(p,build)
                self.assertLess(d["joint"],d["shoulder"])
                self.assertLess(d["waist"],d["chest"])
                self.assertLess(d["neck"],d["joint"]*.45)
                self.assertLess(2*body_x(d["shoulder"],151,"torso",p),100)

    def test_a2_arm_sockets_and_bone_lengths_are_shared(self):
        import math
        from engine.production.cartoon_anatomy import arm_pose,body_profile,torso_dimensions,body_x,rig_y
        for name in ("Alex","Mira","Ava","Sam","Noah","Jordan"):
            p=body_profile(name)
            for pose in ("rest","wave","point","talk","walk","think"):
                for phase in (0,.2,.4,.7):
                    arms=arm_pose(p,1,pose,phase)
                    for sign,(a,e,w) in zip((-1,1),arms):
                        self.assertAlmostEqual(a[0],sign*body_x(torso_dimensions(p,1)["joint"],158,"torso",p))
                        self.assertAlmostEqual(a[1],rig_y(158,p))
                        self.assertAlmostEqual(math.dist(a,e),62)
                        self.assertAlmostEqual(math.dist(e,w),56)

    def test_a3_elbow_has_no_miter_spikes_at_multiple_bends(self):
        import math
        from engine.production.cartoon_anatomy import tapered_segments,joint_angle,two_bone
        for angle in (35,60,90,120,165):
            a=(0.,0.); e=(62.,0.)
            w=(e[0]-56*math.cos(math.radians(angle)),56*math.sin(math.radians(angle)))
            self.assertAlmostEqual(joint_angle(a,e,w),angle)
            pieces=tapered_segments([a,e,w],[10,8,6])
            self.assertEqual(len(pieces),2)
            for p in (pieces[0][1],pieces[0][2],pieces[1][0],pieces[1][3]):
                self.assertAlmostEqual(math.dist(p,e),8)
        for goal in ((20,20),(80,35),(200,0)):
            a,e,w=two_bone((0,0),goal,62,56,(30,70))
            self.assertGreaterEqual(joint_angle(a,e,w),34.999)

    def test_a4_hand_axis_and_wrist_connection(self):
        import math
        from engine.production.cartoon_anatomy import hand_point,wrist_frame
        for elbow,wrist in (((0,0),(0,50)),((0,0),(50,0)),((0,0),(20,-30))):
            for sign in (-1,1):
                u,n=wrist_frame(elbow,wrist,sign)
                self.assertAlmostEqual(u[0]*n[0]+u[1]*n[1],0)
                self.assertEqual(hand_point(elbow,wrist,sign,0,0),wrist)
                self.assertAlmostEqual(math.dist(wrist,hand_point(elbow,wrist,sign,0,20)),20)

    def test_a5_gesture_hands_render_as_connected_actor_silhouettes(self):
        from engine.production.cartoon_renderer import _draw_character,_scene_layout
        from PIL import ImageDraw
        base=Image.new("RGB",(540,960),"#eee8db")
        frames=[]
        for gesture in ("rest","wave","point","think","talk"):
            a=_scene_layout(540,960,["Ava"],"medium","center",gesture,[])[0][0]
            im=base.copy()
            _draw_character(ImageDraw.Draw(im,"RGBA"),a["cx"],a["floor"],a["scale"],
                            "Ava","neutral",gesture,.2,"",0)
            diff=ImageChops.difference(im,base).getbbox()
            self.assertIsNotNone(diff)
            self.assertGreaterEqual(diff[0],a["bounds"][0]-2)
            self.assertLessEqual(diff[2],a["bounds"][2]+2)
            frames.append(im.tobytes())
        self.assertEqual(len(set(frames)),5)

    def test_a6_wardrobe_variants_stay_inside_pose_envelope(self):
        from engine.production.cartoon_renderer import _identity,_scene_layout,_draw_character
        from PIL import ImageDraw
        names={}
        for i in range(80):
            n="Wardrobe "+str(i)
            names.setdefault(_identity(n)["outerwear"],n)
        self.assertEqual(len(names),4)
        bg=Image.new("RGB",(540,960),"#e5dfd3")
        for n in names.values():
            a=_scene_layout(540,960,[n],"medium","center","rest",[])[0][0]
            im=bg.copy()
            _draw_character(ImageDraw.Draw(im,"RGBA"),a["cx"],a["floor"],a["scale"],n,
                            "neutral","rest",0,"",0)
            box=ImageChops.difference(im,bg).getbbox()
            self.assertGreaterEqual(box[0],a["bounds"][0]-2)
            self.assertLessEqual(box[2],a["bounds"][2]+2)

    def test_a7_leg_rig_and_planted_sole_agree(self):
        import math
        from engine.production.cartoon_anatomy import body_profile,leg_pose,rig_y,gait
        for n in ("Ava","Alex","Mira","Sam","Jordan"):
            p=body_profile(n)
            for i in range(40):
                steps=gait(i/40)
                self.assertEqual(max(rig_y(390-lift,p) for _,_,lift in steps),390)
                for sign,end,lift in steps:
                    root,knee,ankle=leg_pose(p,1,sign,end,lift)
                    self.assertLess(abs(ankle[1]-rig_y(372-lift,p)),5)
                    self.assertLess(abs(ankle[0]-end*p["stance"]),5)
                    self.assertGreater(knee[1],root[1])

    def test_a8_balance_shift_does_not_move_the_planted_foot(self):
        import math
        from engine.production.cartoon_anatomy import balance_shift,gait,leg_pose,body_profile
        self.assertEqual(balance_shift("rest",.4),0)
        p=body_profile("Ava")
        for i in range(40):
            t=i/40; shift=balance_shift("walk",t)
            self.assertLessEqual(abs(shift),3.5)
            for sign,end,lift in gait(t):
                a,_,w=leg_pose(p,1,sign,end,lift,shift)
                old,_,old_w=leg_pose(p,1,sign,end,lift,0)
                self.assertAlmostEqual(a[0]-old[0],shift)
                self.assertLess(math.dist(w,old_w),5)

    def test_a_visual_correction_resting_knees_and_elbows_are_near_extended(self):
        from engine.production.cartoon_anatomy import body_profile,leg_pose,arm_pose,joint_angle
        for name in ("Ava","Mira","Alex","Jordan","Noah","Sam"):
            p=body_profile(name)
            for build in (.9,1.,1.1):
                for sign in (-1,1):
                    self.assertGreater(joint_angle(*leg_pose(p,build,sign,sign*32,0)),165)
                for arm in arm_pose(p,build,"rest"):
                    self.assertGreater(joint_angle(*arm),165)

    def test_b1_head_contour_has_closed_continuous_distinct_jaws(self):
        from engine.production.cartoon_face import head_contour,facial_outline
        curves=[head_contour(50,i) for i in range(3)]
        self.assertEqual(len({tuple(c) for c in curves}),3)
        for c in curves:
            for a,b in zip(c,c[1:]+c[:1]):
                self.assertEqual(a[-1],b[0])
            self.assertLessEqual(max(abs(x) for segment in c for x,y in segment),52)
            self.assertEqual(max(y for segment in c for x,y in segment),122)
        self.assertNotEqual(facial_outline("#f1c5a2"),facial_outline("#9b654d"))

    def test_b2_eye_spacing_and_nose_proportions_follow_face_width(self):
        from engine.production.cartoon_face import eye_layout,nose_curve
        for face in (45,50,54):
            for shape in range(3):
                left,right=eye_layout(face,shape,"neutral")
                self.assertGreater(right[0]-left[0],2*left[1])
                self.assertLess(right[0]+right[1],face*.75)
                self.assertGreater(eye_layout(face,shape,"surprised")[0][2],left[2])
                self.assertLess(eye_layout(face,shape,"angry")[0][2],left[2])
                self.assertGreater(nose_curve(shape,60,0)[-1][1],60)

    def test_b3_speech_mouth_changes_continuously_without_excess_opening(self):
        from engine.production.cartoon_face import mouth_expression
        values=[mouth_expression("neutral","talk",i/100,15) for i in range(100)]
        self.assertGreater(len(set(values)),50)
        self.assertTrue(all(.5<=x[2]<=9 for x in values))
        self.assertTrue(all(abs(a[2]-b[2])<1 for a,b in zip(values,values[1:])))
        self.assertLess(mouth_expression("happy","rest",0,15)[1],0)
        self.assertGreater(mouth_expression("sad","rest",0,15)[1],0)

    def test_b4_hairlines_are_closed_and_distinct(self):
        from engine.production.cartoon_face import hairline_segments
        styles=[hairline_segments(50,i) for i in range(4)]
        self.assertEqual(len({tuple(x) for x in styles}),4)
        for c in styles:
            for a,b in zip(c,c[1:]+c[:1]):
                self.assertEqual(a[-1],b[0])
            self.assertLessEqual(max(abs(x) for seg in c for x,y in seg),57)

    def test_b5_feature_identity_and_subtle_turn_are_stable(self):
        from engine.production.cartoon_face import feature_profile,turned_eyes,face_turn
        names=("Ava","Mira","Jordan","Sam","Noah","Alex")
        profiles=[feature_profile(n) for n in names]
        self.assertEqual(profiles,[feature_profile(n) for n in names])
        for key in profiles[0]:
            self.assertGreater(len({p[key] for p in profiles}),1)
        for p in profiles:
            neutral=turned_eyes(50,1,"neutral",0,p)
            turned=turned_eyes(50,1,"neutral",face_turn(True,False,"rest"),p)
            self.assertAlmostEqual(neutral[0][1],neutral[1][1])
            self.assertLess(turned[0][1],turned[1][1])
            self.assertTrue(all(abs(x)+w<46 for x,w,h in turned))

    def test_c1_building_and_people_share_metric_reference(self):
        from engine.production.cartoon_renderer import _scene_layout
        from engine.production.cartoon_metric import metric_stage,rear_facades,pixels_per_metre,HUMAN,RIG
        for w,h in ((540,960),(960,540)):
            a,_=_scene_layout(w,h,["Ava"],"wide","left","rest",[])
            actors,p=metric_stage(w,h,a,"wide","left")
            a=actors[0]
            self.assertAlmostEqual(a["scale"]*RIG/a["stature"],pixels_per_metre(a["floor"],p)*HUMAN)
            self.assertLessEqual(a["scale"]*RIG,h*.31+.01)
            for l,t,r,b,k,height in rear_facades(w,h,p,"residential"):
                self.assertAlmostEqual((b-t)/k,height)
                self.assertGreater(b-t,a["scale"]*RIG)

    def test_c2_road_is_two_real_lanes_and_never_intersects_actor_foot_sweep(self):
        from engine.production.cartoon_renderer import _scene_layout
        from engine.production.cartoon_metric import metric_stage,street_axis,road_edges,pixels_per_metre,LANE
        for composition,mode in (("left","road_right"),("right","road_left")):
            a,_=_scene_layout(540,960,["Ava"],"medium",composition,"walk",[])
            a,p=metric_stage(540,960,a,"medium",composition)
            actor=a[0]; axis=street_axis(540,a,p,mode)
            l,r=road_edges(actor["floor"],axis,p)
            self.assertAlmostEqual(r-l,2*LANE*pixels_per_metre(actor["floor"],p))
            if mode=="road_right":
                self.assertGreater(l,actor["cx"]+82*actor["scale"])
            else:
                self.assertLess(r,actor["cx"]-82*actor["scale"])

    def test_c3_longitudinal_walls_project_to_one_horizon(self):
        from engine.production.cartoon_metric import project,side_wall_vertices,ground_row
        p={"vx":270,"horizon":400,"eye_m":1.55,"focal":850}
        for x in (-5,5):
            v=side_wall_vertices(x,4,8,6.3,p)
            self.assertAlmostEqual(v[0][1],ground_row(4,p))
            self.assertAlmostEqual(v[1][1],ground_row(8,p))
            self.assertAlmostEqual((v[0][0]-p["vx"])/(v[1][0]-p["vx"]),2)
            self.assertAlmostEqual((v[0][1]-v[3][1])/(v[1][1]-v[2][1]),2)
            self.assertEqual(project(x,1.55,4,p)[1],p["horizon"])

    def test_c4_doors_windows_and_tables_use_real_dimensions(self):
        from engine.production.cartoon_metric import opening_dimensions,metric_room_projection,DOOR,HUMAN,TABLE
        from engine.production.cartoon_renderer import _scene_layout
        actors,_=_scene_layout(540,960,["Ava"],"medium","center","rest",[])
        p=metric_room_projection(540,960,actors,"medium")
        if p is not None:
            d=opening_dimensions(actors[0]["floor"],p)
            self.assertAlmostEqual(d["door_h"]/(390*actors[0]["scale"]),DOOR/HUMAN)
            self.assertAlmostEqual(d["table_h"]/d["door_h"],TABLE/DOOR)
        for k in (30,100,200):
            d=opening_dimensions(400+k*1.55,{"horizon":400,"eye_m":1.55})
            self.assertAlmostEqual(d["door_h"],k*2.12)
            self.assertAlmostEqual(d["table_h"],k*.76)
            self.assertGreater(d["door_h"],d["window_h"])

    def test_c_open_city_keeps_far_skyline_at_distinct_depth(self):
        from engine.production.cartoon_metric import city_depth_planes,pixels_per_metre
        p={"base":670,"horizon":400,"eye_m":1.55,"vx":270,"focal":850}
        for district in ("modern","historic","residential","industrial"):
            near,far=city_depth_planes(p,district)
            self.assertGreater(far,p["horizon"])
            self.assertLess(far,near)
            self.assertLess(pixels_per_metre(far,p),pixels_per_metre(near,p)*.35)

    def test_d1_key_light_changes_actor_shading_without_changing_extent(self):
        from engine.production.cartoon_renderer import _draw_character
        from PIL import ImageDraw
        bg=Image.new("RGB",(360,640),"#e5dbcb")
        frames=[]
        for side in (-1,1):
            im=bg.copy()
            _draw_character(ImageDraw.Draw(im,"RGBA"),180,530,1.1,"Ava",
                            "neutral","rest",0,"",0,key_light=side)
            frames.append(im)
        self.assertIsNotNone(ImageChops.difference(*frames).getbbox())
        self.assertEqual(ImageChops.difference(bg,frames[0]).getbbox(),
                         ImageChops.difference(bg,frames[1]).getbbox())

    def test_d2_front_gait_preserves_separate_leg_lanes(self):
        from engine.production.cartoon_anatomy import gait
        for i in range(160):
            left,right=gait(i/160)
            self.assertLess(left[1],-15)
            self.assertGreater(right[1],15)
            self.assertGreater(right[1]-left[1],50)
            self.assertLessEqual(max(left[2],right[2]),11)
            self.assertEqual(min(left[2],right[2]),0)

    def test_d3_extreme_close_up_is_distinct_from_close_up_in_portrait(self):
        from engine.production.cartoon_renderer import _scene_layout
        a,_=_scene_layout(540,960,["Ava"],"close_up","center","rest",[])
        b,_=_scene_layout(540,960,["Ava"],"extreme_close_up","center","rest",[])
        self.assertGreater(b[0]["scale"],a[0]["scale"]*1.15)
        self.assertGreaterEqual(b[0]["bounds"][1],0)

    def test_volume_01_shader_has_directional_tones_and_clips_polygon(self):
        from engine.production.cartoon_volume import material_tile,paint_polygon
        a=material_tile("#bd8061","skin",-1)
        b=material_tile("#bd8061","skin",1)
        self.assertGreater(len(set(a.getdata())),70)
        self.assertNotEqual(a.tobytes(),b.tobytes())
        self.assertEqual(a.getpixel((7,35)),b.getpixel((64,35)))
        im=Image.new("RGB",(90,90),"#ffffff")
        paint_polygon(im,[(20,20),(70,30),(55,70),(25,65)],"#63866d","cloth")
        self.assertEqual(im.getpixel((0,0)),(255,255,255))
        self.assertGreater(len(set(im.crop((30,35,50,55)).getdata())),10)

    def test_volume_02_connected_tube_has_shading_at_bent_elbow(self):
        from engine.production.cartoon_volume import paint_tube
        from engine.production.cartoon_anatomy import tapered_segments
        points=[(30,30),(65,55),(70,15)]
        radii=[9,8,6]
        im=Image.new("RGB",(100,90),"#ffffff")
        paint_tube(im,tapered_segments(points,radii),[(*p,r) for p,r in zip(points,radii)],
                   "#bd8061","skin")
        self.assertNotEqual(im.getpixel((65,55)),(255,255,255))
        self.assertEqual(im.getpixel((5,5)),(255,255,255))
        self.assertGreater(len(set(im.getdata())),20)

    def test_volume_03_head_proportion_and_neck_continuity(self):
        from engine.production.cartoon_anatomy import body_profile,rig_y,body_x
        for name in ("Ava","Mira","Alex","Noah","Jordan","Sam"):
            p=body_profile(name)
            self.assertGreater(rig_y(124,p),74)
            self.assertLess(2*body_x(54,60,"head",p),79)
            self.assertLess(rig_y(124,p),rig_y(150,p))

    def test_volume_04_hair_material_has_different_specular_response(self):
        from engine.production.cartoon_volume import material_tile
        a=material_tile("#59392e","hair",-1)
        b=material_tile("#59392e","cloth",-1)
        self.assertNotEqual(a.tobytes(),b.tobytes())
        self.assertGreater(len(set(a.getdata())),len(set(b.getdata())))

    def test_volume_05_fabric_and_leather_are_distinct_and_deterministic(self):
        from engine.production.cartoon_volume import material_tile
        a=material_tile("#344957","cloth",1)
        b=material_tile("#344957","leather",1)
        self.assertNotEqual(a.tobytes(),b.tobytes())
        self.assertEqual(a.tobytes(),material_tile("#344957","cloth",1).tobytes())

    def test_volume_06_three_quarter_head_is_closed_and_far_eye_foreshortened(self):
        from engine.production.cartoon_face import projected_head,view_eyes,view_yaw,feature_profile
        v=view_yaw("three-quarter view")
        self.assertGreater(v,.25)
        c=projected_head(50,1,v)
        for a,b in zip(c,c[1:]+c[:1]):
            self.assertEqual(a[-1],b[0])
        l,r=view_eyes(50,1,"neutral",v,feature_profile("Mira"))
        self.assertGreater(l[1],r[1])
        self.assertGreater(l[2],r[2])
        self.assertLess(r[0]+r[1],50)

    def test_volume_07_planar_materials_preserve_geometry_and_light_falloff(self):
        from engine.production.cartoon_volume import paint_plane
        im=Image.new("RGB",(100,100),"#ffffff")
        paint_plane(im,[(10,15),(75,15),(90,80),(20,80)],"#b9b8ab",-1,"day","stone")
        self.assertEqual(im.getpixel((0,0)),(255,255,255))
        self.assertNotEqual(im.getpixel((25,25)),im.getpixel((75,70)))
        self.assertGreater(len(set(im.getdata())),25)

    def test_volume_08_vegetation_shading_preserves_ground_anchor(self):
        from engine.production.cartoon_nature import _tree
        from PIL import ImageDraw
        im=Image.new("RGB",(160,160),"#ffffff")
        _tree(ImageDraw.Draw(im),80,145,120,"day",surface=im)
        self.assertNotEqual(im.getpixel((80,142)),(255,255,255))
        self.assertEqual(im.getpixel((0,0)),(255,255,255))
        self.assertGreater(len(set(im.getdata())),100)

    def test_volume_09_soft_shadows_follow_light_and_keep_feet_grounded(self):
        from engine.production.cartoon_volume import soft_cast_shadow
        base=Image.new("RGB",(360,640),"#ddc6a4")
        a=base.copy(); b=base.copy()
        actor={"cx":180,"floor":510,"scale":1.1,"gesture":"rest","facing":1}
        soft_cast_shadow(a,actor,-1,"day","Mira")
        soft_cast_shadow(b,actor,1,"day","Mira")
        left=ImageChops.difference(base,a).getbbox()
        right=ImageChops.difference(base,b).getbbox()
        self.assertGreater(left[2],right[2])
        self.assertNotEqual(a.getpixel((180,511)),base.getpixel((180,511)))
        self.assertEqual(a.getpixel((180,200)),base.getpixel((180,200)))
        self.assertGreater(len(set(a.getdata())),20)

    def test_volume_10_glaze_preserves_underlying_gradient_and_finish_is_deterministic(self):
        from engine.production.cartoon_volume import paint_polygon,glaze_polygon,cinematic_finish
        im=Image.new("RGB",(120,160),"#ffffff")
        paint_polygon(im,[(15,15),(105,15),(105,130),(15,130)],"#bd8061","skin")
        before=im.copy()
        glaze_polygon(im,[(25,25),(90,25),(90,110),(25,110)],"#815f52",.30,3)
        self.assertEqual(im.getpixel((5,5)),before.getpixel((5,5)))
        self.assertNotEqual(im.getpixel((60,60)),before.getpixel((60,60)))
        self.assertGreater(len(set(im.crop((30,30,85,100)).getdata())),30)
        a=cinematic_finish(im,"day",[])
        b=cinematic_finish(im,"day",[])
        self.assertEqual(a.tobytes(),b.tobytes())
        self.assertEqual(cinematic_finish(im,"day",[],"flat lighting").tobytes(),im.tobytes())

    def test_reference_style_contract_is_bounded_and_immutable(self):
        from engine.production.cartoon_style import LEGACY,STYLIZED,resolve_style
        self.assertIs(resolve_style({}),LEGACY)
        self.assertEqual(resolve_style({"style_mode":"stylized_3d_cartoon"}),STYLIZED)
        config={"style_mode":"stylized_3d_cartoon","style_controls":{"eye_scale":1.4}}
        self.assertEqual(resolve_style(config).eye_scale,1.4)
        self.assertEqual(STYLIZED.eye_scale,1.30)
        for c in ({"head_scale":99},{"eye_scale":float("nan")},{"hair_volume":True},{"unknown":1}):
            with self.assertRaises(ValueError):
                resolve_style({"style_mode":"stylized_3d_cartoon","style_controls":c})
        with self.assertRaises(ValueError):
            resolve_style({"style_mode":"unrecognized"})
        with self.assertRaises(ValueError):
            resolve_style({"style_controls":{"head_scale":1.2}})

    def test_reference_style_body_geometry_preserves_scale_and_joint_continuity(self):
        import math
        from engine.production.cartoon_style import STYLIZED,styled_body
        from engine.production.cartoon_anatomy import body_profile,rig_y,arm_pose,leg_pose
        for name in ("Ava","Mira","Alex","Jordan","Noah","Sam"):
            old=body_profile(name)
            p=styled_body(old,STYLIZED)
            self.assertGreater(p["head_width"],old["head_width"])
            self.assertGreater(rig_y(124,p),rig_y(124,old))
            self.assertGreater(rig_y(150,p)-rig_y(124,p),14)
            self.assertEqual(rig_y(390,p),390)
            self.assertEqual(p["height"],old["height"])
            self.assertTrue(all(rig_y(y,p)<rig_y(y+1,p) for y in range(-20,410)))
            for gesture in ("rest","wave","talk","point","walk","think"):
                for a,e,w in arm_pose(p,1,gesture,.3):
                    self.assertAlmostEqual(math.dist(a,e),62)
                    self.assertAlmostEqual(math.dist(e,w),56)
            for sign in (-1,1):
                a,k,w=leg_pose(p,1,sign,sign*32,0)
                self.assertGreater(k[1],a[1])

    def test_reference_style_eyes_and_material_controls_are_effective(self):
        from engine.production.cartoon_style import STYLIZED,styled_eyes
        from engine.production.cartoon_face import eye_layout
        from engine.production.cartoon_volume import material_tile
        old=eye_layout(50,1,"neutral")
        new=styled_eyes(old,50,STYLIZED)
        self.assertGreater(new[0][1],old[0][1])
        self.assertGreater(new[0][2],old[0][2])
        self.assertLess(new[0][1]+new[1][1],new[1][0]-new[0][0])
        self.assertNotEqual(material_tile("#bd8061","skin",-1).tobytes(),
                            material_tile("#bd8061","skin",-1,"day",STYLIZED.material_softness).tobytes())

    def test_reference_style_explicit_legacy_is_pixel_identical_and_new_is_deterministic(self):
        scene={"characters":["Mira"],"setting":"A warm studio room.","camera":"medium",
               "action":"Mira waves hello."}
        with tempfile.TemporaryDirectory() as temp:
            frames=[]
            for i,opts in enumerate(({},{"style_mode":"legacy_2_5d"},
                                      {"style_mode":"stylized_3d_cartoon"},
                                      {"style_mode":"stylized_3d_cartoon"})):
                path=render_scene_png({**scene,**opts},Path(temp)/f"{i}.png",
                                      width=360,height=640,time_seconds=.2)
                with Image.open(path) as im:
                    frames.append(im.copy())
            self.assertIsNone(ImageChops.difference(frames[0],frames[1]).getbbox())
            self.assertIsNotNone(ImageChops.difference(frames[0],frames[2]).getbbox())
            self.assertIsNone(ImageChops.difference(frames[2],frames[3]).getbbox())

    def test_reference_style_actual_silhouettes_fit_all_pose_envelopes(self):
        from PIL import ImageDraw
        from engine.production.cartoon_style import STYLIZED
        from engine.production.cartoon_renderer import _draw_character,_scene_layout
        bg=Image.new("RGB",(360,640),"#ffffff")
        for name in ("Ava","Mira","Jordan","Noah"):
            for pose in ("rest","wave","point","talk","walk","think"):
                a=_scene_layout(360,640,[name],"medium","center",pose,[])[0][0]
                for phase in (0,.4):
                    im=bg.copy()
                    _draw_character(ImageDraw.Draw(im,"RGBA"),a["cx"],a["floor"],a["scale"],
                                    name,"happy",pose,phase,"nod and breathe",0,
                                    surface_image=im,style_profile=STYLIZED)
                    b=ImageChops.difference(bg,im).getbbox()
                    self.assertGreaterEqual(b[0],a["bounds"][0]-2,(name,pose,b,a["bounds"]))
                    self.assertGreaterEqual(b[1],a["bounds"][1]-2)
                    self.assertLessEqual(b[2],a["bounds"][2]+2,(name,pose,b,a["bounds"]))
                    self.assertLessEqual(b[3],a["bounds"][3]+2)

    def test_reference_style_studio_backdrop_preserves_dimensions(self):
        from engine.production.cartoon_style import studio_backdrop
        im=Image.new("RGB",(120,180))
        studio_backdrop(im)
        self.assertEqual(im.size,(120,180))
        self.assertGreater(im.getpixel((60,72))[0],im.getpixel((0,179))[0])
        self.assertGreater(len(set(im.getdata())),15)

    def test_prop_aliases_do_not_match_unrelated_words(self):
        from engine.production.cartoon_renderer import _prop_kinds
        self.assertEqual(_prop_kinds("cardboard box"),["box"])
        self.assertEqual(_prop_kinds(["notebook","smartphone","desk"]),["table","book","phone"])
        self.assertEqual(_prop_kinds(["vegetable","desktop"]),[])

if __name__ == "__main__":
    unittest.main()
