# Scene & Timeline Engine — Implementation 2

## Delivered

- Timestamp-based timeline with explicit duration and canvas dimensions.
- Multiple independently timed actor tracks, each backed by a reusable motion clip.
- Track start/end visibility, optional looping, per-actor position, scale, and style.
- Simple vector props: rectangle, circle, line, and text, each with a visibility interval.
- Camera keyframes with deterministic smooth interpolation of position and zoom.
- Single-frame SVG sampling at an arbitrary timestamp.
- Validation for invalid dimensions, durations, duplicate IDs, unsupported prop types, invalid transforms, non-finite values, and out-of-range keyframes.
- Unit tests for composition, visibility, camera interpolation, and invalid inputs.

## Run

```bash
python -m unittest discover -s tests -v
```

## Current limitations

- Actor tracks use pose clips; there is no inverse kinematics or automatic collision avoidance.
- Props are primitive vector shapes, not a full illustrated asset catalogue.
- Camera movement is a global transform; per-layer parallax and camera targets are not yet implemented.
- Timeline output is a single SVG frame. Audio, subtitles, transitions, preview playback, and MP4 encoding are not included yet.
- The SVG sampler is deterministic but not yet performance-profiled for high-volume frame rendering.

## Acceptance checks

The tests cover two actors in one frame, prop visibility, camera interpolation, duplicate tracks, invalid prop types, and tracks extending beyond the timeline. Run the full suite, including the first foundation tests, before proceeding.

## Next

Add a small original prop library and a timeline preview/export adapter. Then profile sequential frame sampling before FFmpeg integration.
