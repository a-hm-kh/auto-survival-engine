# Character Expressions & Performance

## Procedural face model

Every `SceneActor` has a `FaceExpression` state. The currently supported emotions are:

- `neutral`
- `happy`
- `sad`
- `angry`
- `surprised`
- `fearful`

The state also supports normalized gaze offsets (`gaze_x`, `gaze_y`, each in [-1, 1]) and mouth opening (`mouth_open`, in [0, 1]). Values are validated before rendering. Expressions are rendered as vector eyes, brows/mouth paths, and mouth shapes, so they scale with the head and remain crisp at any output resolution.

## Timeline usage

Pass an expression to an `ActorTrack` to hold that facial state for the track's active interval:

```python
from engine.stickman import FaceExpression, ActorTrack, motion_library

actor = ActorTrack(
    "narrator",
    motion_library()["idle"],
    duration=4.0,
    expression=FaceExpression("surprised", gaze_x=0.15, mouth_open=0.8),
)
```

For animated expressions, attach an `ExpressionClip` to an `ActorTrack`. Numeric gaze and mouth-opening values are smoothly interpolated between keyframes; the emotion style changes at the midpoint between adjacent keyframes. The clip is validated against the actor track duration.

## Validation and tests

Tests cover facial geometry in SVG output, supported emotion validation, normalized gaze and mouth ranges, and expression propagation through timeline rendering.

## Next performance layer

The next stage should introduce phoneme/viseme timing, hand-to-prop attachment constraints, and prop transform tracks. These require explicit temporal models rather than static visual decorations.
