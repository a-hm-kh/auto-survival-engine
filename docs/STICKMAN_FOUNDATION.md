# Stickman Foundation — Implementation 1

## Scope delivered

A dependency-free Python core under `engine/stickman/`, separate from the current desktop UI because the repository does not yet contain a complete application scaffold or a defined renderer integration API.

### Implemented

- Named-joint 2D character pose model.
- Validation for missing joints and non-finite coordinates.
- Character style settings for stroke, stroke width, head radius, accent, and fill.
- Deterministic pose interpolation with smoothstep easing.
- Keyframe motion clips with time clamping and validation.
- Scene and actor validation, including duplicate actor IDs and invalid transforms.
- Single-frame SVG renderer for a minimal Stickman character.
- Reusable original pose presets: standing, pointing, waving, and left/right walking.
- Motion clip library: idle, point_right, wave, and walk_cycle.
- Runnable demo that writes `stickman-demo.svg`.
- Standard-library unit tests; no third-party dependency is needed for this core.

## Run locally

From the repository root:

```bash
python -m unittest discover -s tests -v
python -m engine.stickman.demo
```

The demo writes `stickman-demo.svg` in the current working directory. Open it in a browser to inspect the first vector character.

## Current limitations

- This is a character/pose foundation, not a complete animation editor.
- The renderer currently draws one frame at a time; it does not yet encode MP4.
- Facial expressions, prop assets, scene transitions, camera keyframes, audio, and timeline composition are not implemented yet.
- Pose coordinates are explicit points rather than a full inverse-kinematics rig.
- The accent style token is reserved for later expression/prop styling and is not currently used.

## Acceptance checks

The test suite checks interpolation, motion sampling/clamping, reusable motion presets, walk-cycle return pose, SVG geometry, missing joints, non-finite values, duplicate actor IDs, and invalid style. All tests must pass before moving to timeline integration.

## Next implementation

Implement a timestamp-based scene timeline and frame sampling, then add character expressions and props. Only after those are stable should the renderer add camera movement and FFmpeg integration.
