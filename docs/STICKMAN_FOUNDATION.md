# Stickman Foundation — Implementation 1

## Scope delivered

The first implementation adds a dependency-free Python core under `engine/stickman/`.
It is intentionally separate from the current desktop UI because the repository does
not yet contain a complete application scaffold or a defined renderer integration API.

### Implemented

- A named-joint 2D character pose model.
- Validation for missing joints and non-finite coordinates.
- Character style settings for stroke, stroke width, head radius, accent, and fill.
- Deterministic pose interpolation with smoothstep easing.
- Keyframe motion clips with time clamping and validation.
- Scene and actor validation, including duplicate actor IDs and invalid transforms.
- A single-frame SVG renderer for a minimal stickman character.
- A runnable demo that writes `stickman-demo.svg`.
- Standard-library unit tests; no third-party dependency is needed for this core.

## Run locally

From the repository root:

```bash
python -m unittest discover -s tests -v
python -m engine.stickman.demo
```

The demo writes `stickman-demo.svg` in the current working directory. Open it in a
browser to inspect the first vector character.

## Current limitations

- This is a first character/pose foundation, not a complete animation editor.
- The renderer currently draws one frame at a time; it does not yet encode MP4.
- Facial expressions, prop assets, scene transitions, camera keyframes, audio, and
  timeline composition are not implemented yet.
- Pose coordinates are explicit points rather than a full inverse-kinematics rig.
- `accent` is reserved for later expression/prop styling and is not currently used.

## Acceptance checks

The first foundation is accepted only when all unit tests pass and the demo SVG is
produced. The current test suite checks interpolation, motion sampling/clamping,
SVG geometry, missing joints, non-finite values, duplicate actor IDs, and invalid style.

## Next implementation

Add a rig/pose library and a small set of reusable motion clips (idle, point, wave,
walk cycle), then implement a timestamp-based scene timeline and frame sampling.
Only after those are stable should the renderer add camera movement, props, and FFmpeg.
