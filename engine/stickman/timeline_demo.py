"""Render sample frames from a multi-actor Stickman timeline."""
from pathlib import Path

from .presets import motion_library, standing_pose
from .core import MotionClip
from .assets import instantiate_asset
from .timeline import (
    ActorTrack, CameraKeyframe, CameraTrack, HandAttachment, Prop, Timeline, render_timeline_svg,
)


def build_demo_timeline() -> Timeline:
    motions = motion_library()
    guest_idle = MotionClip(1.0, [(0.0, standing_pose()), (1.0, standing_pose())])
    return Timeline(
        width=960,
        height=540,
        duration=3.0,
        background="#ffffff",
        actors=[
            ActorTrack(
                "host", motions["wave"], start=0.0, duration=3.0,
                x=120, y=125, scale=1.35,
            ),
            ActorTrack(
                "guest", guest_idle, start=0.6, duration=2.4,
                x=560, y=125, scale=1.35,
            ),
        ],
        props=[
            Prop(
                "speech-panel", "rect", 610, 100, 250, 90,
                fill="#f3f3f3", start=0.6, end=3.0,
            ),
            Prop(
                "speech-text", "text", 640, 155, text="HELLO THERE",
                start=0.6, end=3.0,
            ),
            Prop(
                "accent-dot", "circle", 850, 90, width=22, height=22,
                fill="#e0a526", start=0.6, end=3.0,
            ),
            *instantiate_asset("house", "demo-house", 40, 300, scale=0.75, start=0.0, end=3.0),
            *instantiate_asset("tree", "demo-tree", 800, 280, scale=0.65, start=0.0, end=3.0),
        ],
        attachments=[
            HandAttachment(
                "guest-phone-grip", "guest", "wrist_r",
                Prop("guest-phone", "rect", 0, 0, 18, 34, fill="#222222", stroke="#171717"),
                offset_x=2, offset_y=0, rotation=8, scale=1.0,
                start=0.6, end=3.0,
            ),
        ],
        camera=CameraTrack([
            CameraKeyframe(0.0, 0.0, 0.0, 1.0),
            CameraKeyframe(3.0, -18.0, 0.0, 1.05),
        ]),
    )


def main() -> None:
    timeline = build_demo_timeline()
    output_dir = Path("stickman-timeline-demo")
    output_dir.mkdir(parents=True, exist_ok=True)
    for index, timestamp in enumerate((0.25, 1.5, 2.75)):
        output = output_dir / f"frame-{index + 1}.svg"
        output.write_text(render_timeline_svg(timeline, timestamp), encoding="utf-8")
        print(f"Wrote {output.resolve()}")


if __name__ == "__main__":
    main()
