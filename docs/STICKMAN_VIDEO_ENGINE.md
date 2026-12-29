# Minimal Stickman Video Engine — Technical Specification

## 1. Goal

Build a local-first, deterministic 2D animation and video-rendering engine for original minimal Stickman explainers. It must support Shorts and long-form, reuse consistent character rigs and assets, run on a modest Windows laptop, and integrate with the existing Tauri + React + TypeScript desktop shell, Python + FastAPI local service, SQLite storage, and FFmpeg media pipeline.

The engine is not an AI text-to-video wrapper. AI proposes scripts, scene plans, asset descriptions, and motion choices; a deterministic renderer executes a validated scene manifest using owned vector assets and reusable motion clips.

## 2. Non-goals

- No 3D character pipeline.
- No requirement to generate a new AI image for every frame.
- No copying another publisher's character, artwork, scripts, thumbnails, or distinctive scene layouts.
- No assumption that all videos can be produced without review.
- No hard-coded 100-day survival series or fixed episodic premise.
- No paid generation service is required for the core renderer.

## 3. System boundaries

### Desktop UI
Tauri + React + TypeScript:
- Project and episode workspace.
- Script and source review.
- Storyboard/scene timeline.
- Character and asset library.
- Preview, audio mixer, render queue, and render diagnostics.
- Approval gates and publishing controls.

### Local orchestration service
Python + FastAPI:
- Project and scene-manifest validation.
- Persistent job queue with pause, retry, cancellation, and resume.
- Asset registry and file management.
- Renderer process orchestration.
- FFmpeg assembly and quality checks.
- SQLite persistence and audit logs.

### Animation/render core
Use a deterministic 2D vector scene model:
- Characters built from named joints, limbs, face elements, clothing/accessory paths, and style tokens.
- Scene elements include characters, props, diagrams, text, backgrounds, and camera.
- Motion clips define pose/action over time and can be parameterised.
- A timeline resolves clips, easing, layering, camera movement, and sound cues.
- Render frames in a streaming fashion to FFmpeg; do not retain an entire long-form frame sequence in RAM or on disk.

### Media output
FFmpeg handles:
- Video encoding and muxing.
- Narration, music, and effects mixing.
- Loudness/peak checks.
- Subtitle burn-in or sidecar export.
- Final metadata and technical validation.

## 4. Scene manifest

Use a versioned JSON scene manifest. Every scene must be reproducible from its manifest and referenced asset versions.

Required top-level fields:
- schema_version
- project_id
- video_id
- format: short | long
- canvas: width, height, fps, background
- duration_seconds
- style_profile_id
- asset_versions
- scenes[]

Each scene contains:
- scene_id and order
- start_seconds and duration_seconds
- narration_segment_id and optional transcript range
- visual_intent
- actors[] with character_id, start_pose, motion_clip, parameters, and layer
- props[] with asset_id, transform, and layer
- graphics[] for labels, arrows, charts, maps, or diagrams
- camera keyframes
- transition_in and transition_out
- audio_cues[] with asset_id or generated cue description, start, duration, gain, and ducking group
- evidence_refs[] for factual claims represented visually

Validation rules:
- No negative duration or overlapping invalid scene ranges.
- Referenced assets and motion clips must exist and be versioned.
- All coordinates and transforms must be finite.
- Text must fit the safe area and pass minimum-size checks.
- Narration timing must not exceed the video timeline.
- Audio cues must have valid gain and timing.
- Factual scenes must link to evidence records.
- Missing optional visuals may use a documented fallback; missing required assets must fail the job with a clear error.

## 5. Character rig

A character is defined once and reused:
- Root/pelvis anchor.
- Torso anchor.
- Neck/head anchor.
- Left/right shoulder, elbow, wrist.
- Left/right hip, knee, ankle.
- Face components: eyes, brows, mouth; optional expression presets.
- Optional clothing/accessory vector paths.

The rig stores joint coordinates in a canonical local coordinate system. Poses are named joint-angle or joint-position maps. The renderer interpolates between poses using deterministic easing and applies inverse/forward kinematics only where needed.

Keep style parameters centralised:
- head size and outline
- limb and torso stroke widths
- joint caps
- face spacing
- palette and accent colour
- shadow policy (default off or minimal)

## 6. Motion library

Create reusable, parameterised clips rather than hand-authoring every frame:
- idle/breathe
- blink
- look left/right/up/down
- point left/right/up/down
- walk/run
- sit/stand
- reach/grab/release
- hold/show object
- react/surprise/confused
- fall/impact/recover
- explain/talk gesture

Each clip defines duration, key poses, easing, loop policy, root displacement, and optional sound cue markers. Clips must be interruptible and blendable at defined transition points. Avoid robotic looping by adding deterministic small timing/pose variation with a saved seed.

## 7. Rendering approach

Preferred first implementation:
1. Build a lightweight 2D scene renderer around SVG/vector geometry.
2. Use a frame sampler to evaluate scene state at timestamp t.
3. Rasterise each sampled frame with anti-aliasing.
4. Stream raw frames to FFmpeg stdin for encoding.
5. Render audio independently, then mux and validate.

Do not create thousands of temporary PNG files for long-form renders. Use bounded buffers and a configurable render resolution/quality profile.

Initial profiles:
- Shorts: 1080x1920, 30 fps, H.264 MP4, AAC audio.
- Long-form: 1920x1080, 30 fps, H.264 MP4, AAC audio.
- Preview: 720p or lower, reduced frame rate where useful.

The renderer must expose progress, current scene, elapsed time, estimated remaining time, memory use, and actionable error messages. If the laptop is under load, lower preview quality or pause background rendering rather than destabilising the machine.

## 8. Audio system

Separate tracks:
- narration (primary)
- music
- sound effects
- optional ambience

Use narration as the ducking side-chain/control signal. Apply configurable attack, release, threshold, ratio or equivalent gain envelope so music and effects automatically reduce during speech. Provide independent track gain, per-cue gain, fades, peak protection, and final loudness analysis.

Never claim sound effects are generated if the provider is unavailable. The engine should support both licensed library assets and optional generation providers behind adapters.

## 9. AI integration boundaries

AI may:
- research topic candidates and summarise sources;
- draft scripts and alternate hooks;
- map claims to source records;
- propose scene beats and visual intent;
- select existing assets and motion clips;
- propose new asset prompts or vector descriptions;
- create title/thumbnail variants.

AI must not:
- invent citations or claim that a source supports text it does not support;
- silently replace approved script content;
- silently change the character bible;
- publish without the configured approval policy;
- treat proxy trend data as direct YouTube demand.

A human review gate is required for sources, final script, scene plan, and final render before first publication.

## 10. Job model and recovery

Jobs should be idempotent and persist:
- job_id, project_id, video_id, stage, status, progress
- input manifest hash and asset version IDs
- start/end timestamps
- retry count and error category
- output paths and checksums
- cancellation/pause state

Stages:
research → script → fact review → storyboard → asset resolution → voiceover → animation render → audio mix → mux → QA → approval → publish.

A failed stage resumes from the last validated checkpoint. Re-running a stage with identical inputs should not duplicate assets or create ambiguous outputs.

## 11. Quality gates

Automated checks:
- manifest schema and references
- missing/corrupt media
- video duration, resolution, fps, codec, and audio stream
- black/frozen frame detection
- clipped text and safe areas
- audio clipping and loudness
- narration/effects balance
- subtitle timing and text overflow
- file checksum and output existence

Human checks:
- story clarity and pacing
- factual accuracy and source adequacy
- visual continuity and character consistency
- pronunciation and subtitle quality
- thumbnail/title promise accuracy

A render that fails a required automated check must not enter the publishing queue.

## 12. Testing strategy

Unit tests:
- scene manifest validation
- joint transforms and pose interpolation
- motion clip timing and blending
- camera interpolation
- audio gain/ducking envelope
- timeline boundary conditions
- deterministic seed/reproducibility

Integration tests:
- one actor + one prop + camera move
- two actors interacting
- narration plus overlapping music/effects
- portrait and landscape output
- render interruption and resume
- missing asset and corrupted asset failures

Golden tests:
- fixed manifest and seed produce frame snapshots within a defined tolerance.
- Compare output metadata and audio analysis, not only file existence.

Performance tests:
- short preview and full-resolution short.
- 6–12 minute long-form render with bounded memory.
- CPU/RAM monitoring on the target Windows laptop.

## 13. Implementation milestones

1. **Foundation and contract:** schemas, character rig, asset registry, manifest validator, deterministic timeline.
2. **First visible renderer:** one character, a few poses, props, camera, portrait/landscape preview.
3. **Motion system:** reusable clips, transitions, multiple actors, deterministic variation.
4. **Audio integration:** narration alignment, music/effects tracks, ducking, fades, loudness checks.
5. **Production pipeline:** scene planning, asset resolution, persistent jobs, resume/retry, render queue.
6. **Editorial and analytics integration:** scripts, evidence review, metadata, performance feedback.
7. **Publishing integration:** YouTube OAuth, upload validation, scheduled/manual approval, post-publish analytics.

Each milestone must include tests and documented limitations before the next begins.
