# Auto Survival Engine

A local-first Windows desktop application for researching, producing, publishing, and learning from an original English-language YouTube channel.

## Approved channel direction

- **Content:** hybrid educational storytelling — strange facts, real stories, science explained, hypothetical "What If?" scenarios, and history/mystery.
- **Visual identity:** simple original Stickman characters with minimal clothing, set inside lightweight stylized 3D/2.5D environments; story-specific objects and landmarks are selected or built to fit each script.
- **Language:** English narration and on-screen text for a global audience.
- **Formats:** Shorts and long-form, with Shorts used to test ideas and long-form used for topics that merit deeper treatment.
- **Editorial standard:** research-backed claims, transparent uncertainty, original scripts and assets.

The former fixed "100 Days" story format is not part of the approved channel strategy.

## Product goals

- A polished desktop dashboard for channel health, content pipeline, publishing, competitor research, niche intelligence, and analytics.
- A resumable production workflow with persistent project state and asset/story continuity.
- A script-to-video production engine prioritizing research, story breakdown, scene-specific visuals, voice-over timing, sound design, editing, and FFmpeg rendering. Stickman animation is a simple supporting layer.
- Human approval by default for scripts, final renders, and publishing; unattended publishing must be explicitly enabled.
- Local execution on the owner's Windows laptop, with visible background jobs, errors, and resource usage.
- Budget-aware integrations: prefer free/local tools where practical; paid services remain opt-in.

## Planned architecture

- Desktop shell: Tauri
- UI: React + TypeScript
- Local service: Python + FastAPI
- Storage: SQLite initially
- Visuals: simple deterministic Stickman renderer + lightweight stylized 3D/2.5D environments + procedural diagrams/maps/objects + reviewed generated/reference assets
- Media pipeline: FFmpeg
- YouTube: Data API and Analytics API
- Background work: persistent jobs with retry, pause, cancellation, and resume support

## Specifications and implementation notes

- [Channel strategy](docs/CHANNEL_STRATEGY.md)
- [Visual production direction](docs/VISUAL_PRODUCTION_DIRECTION.md)\n- [Minimal Stickman video engine](docs/STICKMAN_VIDEO_ENGINE.md)
- [Character and motion foundation](docs/STICKMAN_FOUNDATION.md)
- [Scene and timeline engine](docs/SCENE_TIMELINE.md)
- [Illustrated asset library and SVG export](docs/ASSET_LIBRARY_EXPORT.md)
- [Character expressions and performance](docs/CHARACTER_EXPRESSIONS.md)

## Current status

**Implemented:** dependency-free Python Stickman foundation with named-joint poses, validation, deterministic interpolation, reusable idle/point/wave/walk clips, and SVG rendering. The scene timeline supports multiple independently timed actors, looping clips, primitive props, camera position/zoom keyframes, and timestamp-based SVG frame sampling. A reusable original vector asset catalogue includes cars, houses, phones, money, trees, and buildings. A standard-library exporter writes numbered SVG frame sequences with JSON manifests. Characters now support procedural neutral, happy, sad, angry, surprised, and fearful faces, gaze offsets, and adjustable mouth opening. Timed expression clips interpolate gaze and mouth movement. Props can also attach to an actor's left or right wrist and follow the sampled wrist position with configurable local offset, scale, rotation, and visibility interval. This is a lightweight convenience feature; advanced character physics and rigging are explicitly out of scope.

**Automated tests:** standard-library unittest suites cover the character core, timeline, asset catalogue, and SVG sequence exporter. GitHub Actions is configured to run the complete test suite on pushes and pull requests; check the Actions run for the current result.

**Not yet implemented:** the main production pipeline (script-to-scene planning, broad scene-specific asset construction, stylized 3D environment renderer, voice-over generation/import and alignment, sound-effect generation/planning and audio mixing, editing timeline, preview playback, FFmpeg video encoding, desktop integration, YouTube connection, analytics ingestion, and publishing). Advanced character physics, finger gripping, and realistic rigging are out of scope. Do not treat UI controls or planned integrations as implemented unless their backend behaviour and tests exist.


## 48-hour MVP release scope

The first release is intentionally narrow: turn an approved English narration script into a validated scene blueprint, allow the creator to review/edit the scene directions, render a consistent simple Stickman-led visual sequence, add narration and a restrained sound bed, export an MP4, and complete a human quality check. Research automation, channel analytics, competitor intelligence, auto-publishing, advanced 3D modelling, and complex character animation are not release blockers and are deferred.

The initial script planner is deterministic and transparent. It preserves narration and proposes visual categories from simple cues and optional per-scene visual notes. It is not an autonomous factual researcher or a universal image generator. The example workflow is:

```bash
python -m engine.production.cli examples/columbus_script.json output/columbus_blueprint.json
python -m unittest discover -s tests -v
```

A scene blueprint is an intermediate production plan, not an MP4. Voice-over, visual rendering, audio mixing, and final video assembly must each be implemented and validated before the MVP can be called end-to-end complete.

## Run tests and demos

```bash
python -m unittest discover -s tests -v
python -m engine.stickman.demo
python -m engine.stickman.timeline_demo
```

The demos write SVG files in the current working directory.

## Security

- Never commit OAuth tokens, API keys, or credentials.
- Use OAuth and least-privilege scopes.
- Keep manual approval enabled until the owner explicitly enables auto-publishing.
- Add per-job cost limits and a global pause switch before paid generation integrations.
