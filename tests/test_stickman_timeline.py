import unittest

from engine.stickman.core import ExpressionClip, FaceExpression, MotionClip, ValidationError
from engine.stickman.presets import motion_library, standing_pose
from engine.stickman.timeline import (
    ActorTrack, CameraKeyframe, CameraTrack, HandAttachment, Prop, Timeline, render_timeline_svg,
)


class TimelineTests(unittest.TestCase):
    def make_timeline(self):
        clip = motion_library()["wave"]
        return Timeline(
            width=640, height=360, duration=3.0,
            actors=[
                ActorTrack("host", clip, start=0, duration=2.0, x=30, y=20),
                ActorTrack("guest", MotionClip(1.0, [(0, standing_pose()), (1, standing_pose())]),
                           start=1.0, duration=2.0, x=300, y=20, scale=0.8),
            ],
            props=[
                Prop("title-card", "rect", 420, 70, 150, 55, fill="#f3f3f3", start=0.5, end=2.5),
                Prop("label", "text", 430, 105, text="HELLO", start=0.5, end=2.5),
            ],
            camera=CameraTrack([
                CameraKeyframe(0, 0, 0, 1.0),
                CameraKeyframe(3, -20, 0, 1.2),
            ]),
        )

    def test_actor_track_samples_expression_keyframes_over_time(self):
        timeline = Timeline(640, 360, 2, [
            ActorTrack(
                "host", motion_library()["idle"], duration=2,
                expression_clip=ExpressionClip(2, [
                    (0, FaceExpression("neutral", mouth_open=0)),
                    (2, FaceExpression("surprised", mouth_open=1)),
                ]),
            )
        ])
        first = render_timeline_svg(timeline, 0.0)
        last = render_timeline_svg(timeline, 2.0)
        self.assertNotIn("<ellipse", first)
        self.assertIn("<ellipse", last)

    def test_actor_track_expression_is_rendered(self):
        timeline = Timeline(640, 360, 2, [
            ActorTrack("host", motion_library()["idle"], duration=2,
                       expression=FaceExpression("surprised", mouth_open=0.8))
        ])
        svg = render_timeline_svg(timeline, 0.5)
        self.assertIn("<ellipse", svg)

    def test_attached_prop_follows_actor_wrist_motion(self):
        base = motion_library()["wave"]
        timeline = Timeline(
            640, 360, 2,
            [ActorTrack("host", base, duration=2, x=10, y=20, scale=2)],
            attachments=[
                HandAttachment(
                    "phone-grip", "host", "wrist_r",
                    Prop("held-phone", "rect", 0, 0, 12, 24),
                    offset_x=3, offset_y=4, start=0, end=2,
                )
            ],
        )
        first = render_timeline_svg(timeline, 0)
        later = render_timeline_svg(timeline, 1)
        self.assertIn('id="phone-grip"', first)
        self.assertIn('id="held-phone"', first)
        self.assertNotEqual(first, later)

    def test_attachment_rejects_unknown_actor_and_bad_joint(self):
        for actor_id, joint in (("missing", "wrist_r"), ("host", "head")):
            timeline = Timeline(
                640, 360, 2,
                [ActorTrack("host", motion_library()["idle"], duration=2)],
                attachments=[HandAttachment(
                    "grip", actor_id, joint, Prop("held", "rect", 0, 0)
                )],
            )
            with self.assertRaises(ValidationError):
                timeline.validate()

    def test_attachment_defaults_to_actor_track_end(self):
        timeline = Timeline(
            640, 360, 3,
            [ActorTrack("host", motion_library()["idle"], start=1, duration=1)],
            attachments=[HandAttachment(
                "grip", "host", "wrist_l", Prop("held", "rect", 0, 0),
                start=1,
            )],
        )
        timeline.validate()
        self.assertIn('id="held"', render_timeline_svg(timeline, 1.5))
        self.assertNotIn('id="held"', render_timeline_svg(timeline, 2.5))

    def test_attachment_interval_must_fit_actor_track(self):
        timeline = Timeline(
            640, 360, 3,
            [ActorTrack("host", motion_library()["idle"], start=1, duration=1)],
            attachments=[HandAttachment(
                "grip", "host", "wrist_l", Prop("held", "rect", 0, 0),
                start=0.5, end=1.5,
            )],
        )
        with self.assertRaises(ValidationError):
            timeline.validate()

    def test_composes_two_actors_props_and_camera(self):
        svg = render_timeline_svg(self.make_timeline(), 1.5)
        self.assertIn('id="host"', svg)
        self.assertIn('id="guest"', svg)
        self.assertIn('id="title-card"', svg)
        self.assertIn("HELLO", svg)
        self.assertIn('transform="translate(', svg)

    def test_actor_visibility_respects_track_interval(self):
        svg = render_timeline_svg(self.make_timeline(), 0.25)
        self.assertIn('id="host"', svg)
        self.assertNotIn('id="guest"', svg)

    def test_props_respect_visibility_interval(self):
        svg = render_timeline_svg(self.make_timeline(), 2.8)
        self.assertNotIn('id="title-card"', svg)
        self.assertNotIn("HELLO", svg)

    def test_camera_interpolates(self):
        camera = CameraTrack([CameraKeyframe(0, 0, 0, 1), CameraKeyframe(2, 10, 4, 2)])
        camera.validate(2)
        sampled = camera.sample(1)
        self.assertAlmostEqual(sampled.x, 5)
        self.assertAlmostEqual(sampled.zoom, 1.5)

    def test_rejects_duplicate_actor_tracks(self):
        timeline = self.make_timeline()
        duplicate = Timeline(640, 360, 3, [timeline.actors[0], timeline.actors[0]])
        with self.assertRaises(ValidationError):
            duplicate.validate()

    def test_rejects_invalid_prop_kind(self):
        timeline = Timeline(640, 360, 3, [self.make_timeline().actors[0]], [Prop("bad", "sprite", 0, 0)])
        with self.assertRaises(ValidationError):
            timeline.validate()

    def test_rejects_actor_outside_timeline(self):
        timeline = Timeline(640, 360, 3, [
            ActorTrack("late", motion_library()["idle"], start=2.5, duration=1)
        ])
        with self.assertRaises(ValidationError):
            timeline.validate()

    def test_rejects_non_finite_frame_time(self):
        with self.assertRaises(ValidationError):
            render_timeline_svg(self.make_timeline(), float("nan"))

    def test_samples_empty_gap_without_crashing(self):
        timeline = Timeline(
            320, 180, 2,
            [ActorTrack("brief", motion_library()["idle"], start=0, duration=0.5)],
        )
        svg = render_timeline_svg(timeline, 1.0)
        self.assertIn("<svg", svg)
        self.assertIn("<rect", svg)
        self.assertNotIn('id="brief"', svg)


if __name__ == "__main__":
    unittest.main()
