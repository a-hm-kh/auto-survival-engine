# Illustrated Asset Library & SVG Sequence Export

## Asset catalogue

The dependency-free vector catalogue currently provides six reusable original assets:

- car
- house
- phone
- money
- tree
- building

Each template is composed of simple validated shapes. Use `instantiate_asset` to place a named asset at a position, scale it, and assign a visibility interval. Each instance receives unique prop IDs so multiple copies can coexist in one timeline.

## SVG sequence export

`export_svg_frames` samples a timeline at a selected frame rate and writes numbered SVG frames plus a JSON manifest. It uses only the Python standard library and deliberately refuses to overwrite existing files unless `overwrite=True` is explicitly supplied.

Example:

```python
from engine.stickman.assets import instantiate_asset
from engine.stickman.exporter import export_svg_frames
from engine.stickman.timeline import Timeline

props = instantiate_asset("car", "car-main", 420, 260, scale=0.8, start=0, end=4)
# Include props in a Timeline alongside one or more ActorTrack entries.
manifest = export_svg_frames(timeline, "renders/scene-01", fps=30)
```

## Validation

Tests cover catalogue contents, scaled placement, unique IDs, visibility propagation, unknown assets, invalid scale, deterministic frame naming, manifest contents, overwrite protection, and invalid export settings.

## Boundaries

This stage exports SVG image sequences only. It does not encode MP4, mix narration or sound effects, render subtitles, or create a live preview player. FFmpeg integration is a later stage after sequence export and timing behaviour are stable.
