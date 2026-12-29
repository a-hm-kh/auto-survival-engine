"""Generate a simple static SVG frame to verify the Stickman renderer."""
from pathlib import Path
from .core import Pose, Scene, SceneActor, render_svg

POSE = Pose({
    "head": (180, 75), "neck": (180, 98),
    "shoulder_l": (165, 104), "elbow_l": (145, 122), "wrist_l": (132, 145),
    "shoulder_r": (195, 104), "elbow_r": (215, 120), "wrist_r": (235, 105),
    "hip": (180, 160), "knee_l": (165, 200), "ankle_l": (160, 245),
    "knee_r": (195, 200), "ankle_r": (200, 245),
})


def main() -> None:
    scene = Scene(360, 300, actors=[SceneActor("channel-host", POSE)])
    output = Path("stickman-demo.svg")
    output.write_text(render_svg(scene), encoding="utf-8")
    print(f"Wrote {output.resolve()}")


if __name__ == "__main__":
    main()
