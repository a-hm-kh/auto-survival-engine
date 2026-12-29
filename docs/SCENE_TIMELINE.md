# Scene & Timeline Engine — Implementation 2

## Delivered

- Timestamp-based timeline with explicit duration and canvas dimensions.
- Multiple independently timed actor tracks, each backed by a reusable motion clip.
- Track start/end visibility, optional looping, per-actor position, scale, and style.
- Simple vector props: rectangle, circle, line, and text, each with a visibility interval.
- Wrist attachments that follow an actor's animated wrist joint, including local offset, scale, rotation, and visibility timing.
- Attachment validation for actor references, supported wrist joints, unique IDs, finite transforms, and intervals contained within the actor track.
- A demo phone attached to the guest character's right wrist.
- Camera keyframes with deterministic smooth interpolation of position and zoom.
- Single-frame SVG sampling at an arbitrary timestamp.
- Validation for invalid dimensions, durations, duplicate IDs, unsupported prop types, invalid transforms, non-finite values, and out-of-range keyframes.
- A runnable multi-actor scene demo that exports three timestamped SVG frames.
- Unit tests for composition, visibility, camera interpolation, empty timeline gaps, and invalid inputs.

## Run

```bash
python -m unittest discover -s tests -v
python -m engine.stickman.timeline_demo
```

The demo writes three SVG frames under `stickman-timeline-demo/`.

## Current limitations

- Actor tracks use pose clips; there is no inverse kinematics or automatic collision avoidance.
- Hand attachments are rigid wrist followers, not full inverse-kinematics grips: fingers do not wrap around the object and no collision solver is present.
- Attachment rotation is currently a fixed angle; it does not yet infer hand orientation from the forearm.
- Props are primitive vector shapes at the timeline layer; the separate reusable asset catalogue can compose larger illustrations.
- Camera movement is a global transform; per-layer parallax and camera targets are not yet implemented.
- Timeline output is a single SVG frame at a time. Audio, subtitles, transitions, preview playback, and MP4 encoding are not included yet.
- The SVG sampler is deterministic but not yet performance-profiled for high-volume frame rendering.

## Acceptance checks

The test suite covers two actors in one frame, prop visibility, camera interpolation, duplicate tracks, invalid prop types, out-of-range tracks, non-finite sample times, and gaps with no active actor. Run the full suite, including the first foundation tests, before proceeding.

## Next

Add hand pose/IK constraints and animated prop transform tracks, then add phoneme-driven visemes and profile sequential frame sampling before FFmpeg integration.
