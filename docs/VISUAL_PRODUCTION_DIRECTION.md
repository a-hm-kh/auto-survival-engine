# Visual Production Direction

> **Current development direction (2026-12-31):** Original Brick World construction-toy style. The previous stickman/human visual direction below is historical; see [Brick World migration decision](BRICK_WORLD_MIGRATION.md) for the active architecture, acceptance gates and compatibility rules. The script-to-video pipeline remains in scope.

## Product decision

The product is a script-to-video production system. Character animation is a supporting visual layer, not the centre of the product. Prioritize script intelligence, visual storytelling, voice-over, sound design, editing, and reliable final rendering.

## Approved visual identity

- Main characters: simple, original Stickmen with a small set of readable poses, expressions, and optional minimal clothing.
- Characters must remain visually simple. Do not build realistic rigs, finger-level animation, inverse kinematics, collision simulation, or detailed physics.
- Environments: lightweight stylized 3D / 2.5D backgrounds with a coherent Stickman-like art direction. Use simple geometry, low-poly shapes, restrained materials, soft lighting, and smooth camera movement. Keep rendering suitable for the owner's modest Windows laptop; avoid photorealistic assets and expensive real-time effects.
- Story objects and landmarks: create scene-specific visual assets as needed. A small reusable catalogue is useful, but must never limit what a script can depict.

## Script-to-video pipeline (priority order)

1. **Research and script** — discover a topic, verify factual claims, write a narration-led script, and preserve sources/uncertainty.
2. **Story breakdown** — split the script into scenes and beats. Each beat records narration, intended emotion, visual subject, action, camera framing, on-screen text, and estimated duration.
3. **Visual direction and asset planning** — infer the actual objects, places, people, maps, diagrams, vehicles, buildings, machines, and historical details required by each beat. Select the best visual method per shot:
   - simple Stickman action;
   - reusable 2D/3D prop;
   - procedural illustration assembled from geometry;
   - stylized 3D environment or landmark;
   - map, route, timeline, diagram, or typography;
   - generated/reference image or footage when procedural construction is inefficient.
4. **Asset construction** — build reusable modular parts and scene-specific assets. Support arbitrary subject descriptions through a staged asset workflow: identify subject → research visual references → choose geometry/components → construct → preview → revise → save to project library. Do not claim that a single primitive renderer can draw literally anything.
5. **Voice-over** — generate or import narration, support voice selection and pronunciation notes, then align words/phrases to accurate timestamps. The voice track is the timing source for final scene durations.
6. **Sound design** — plan and generate/find suitable ambience, music, and sound effects from scene actions and narration. Place them on separate tracks, duck music under narration, and automatically keep effects from masking the speaker. Provide per-track gain, fades, peak/loudness checks, and final mix preview.
7. **Editing and composition** — assemble scenes, camera moves, transitions, kinetic typography, captions, maps, diagrams, and visual accents on a timeline synchronized to voice-over.
8. **Quality control and render** — preview the full video and individual scenes; detect missing assets, silent sections, clipping, narration masking, subtitle timing errors, visual repetition, and aspect-ratio mistakes; then render with FFmpeg.
9. **Publishing and learning** — create metadata, request approval, publish when authorized, and use channel/competitor analytics to improve future topic and creative decisions.

## Historical and story asset coverage

The visual engine must be able to illustrate the specific subjects demanded by a story, including (illustrative examples):
- European and American history: the Eiffel Tower, Columbus-era ships, ports, old cities, forts, castles, historical clothing, maps, and period tools.
- Engineering and infrastructure: dams, waterwheels, bridges, canals, factories, railways, and construction stages.
- Geography and exploration: islands, coastlines, oceans, routes, settlements, and changing maps.
- Science and unusual stories: machines, cross-sections, mechanisms, diagrams, timelines, and explanatory comparisons.

These are examples of visual coverage, not a requirement to create every asset manually in advance. The editorial focus for historical storytelling is European and American history rather than Arab history. Other channel pillars (science, strange facts, real stories, and What If) remain available.

## Practical rendering strategy

Use a hybrid renderer rather than forcing every shot into one representation:
- Keep Stickman characters and simple overlays deterministic and lightweight.
- Use a lightweight WebGL/Three.js-style scene layer for stylized 3D environments and camera movement, subject to a laptop performance budget.
- Use procedural SVG/canvas/vector construction for maps, diagrams, labels, timelines, and many objects.
- Use approved generated/reference assets for unusually complex subjects where procedural modelling would consume too much time.
- Composite and encode final scenes with FFmpeg.

The renderer should expose a consistent visual style, asset metadata, camera presets, and a project asset library. All generated or sourced assets must be reviewable and reusable.

## Scope guardrails

- Do not spend upcoming milestones on realistic character physics, finger articulation, advanced hand constraints, or complex ragdoll behaviour.
- Keep existing Stickman pose, expression, timeline, and basic attachment code as a lightweight foundation; maintain tests, but treat it as a supporting subsystem.
- Prioritize a working end-to-end vertical slice: script → scene plan → visuals → voice-over → sound mix → edit → MP4.
- Build the production pipeline in testable stages. Do not mark a feature complete until it has an executable implementation and automated or reproducible validation.


## 48-hour release constraint

Freeze feature scope around one dependable end-to-end output. The release must prioritize the script/scene plan, a usable visual fallback for every scene, narration, basic sound mixing, MP4 export, and a final QA pass. Advanced asset generation, automatic research, YouTube analytics, and auto-publishing are deferred unless the core video path is already stable. Do not label the product launch-ready while any required stage is only a specification or mock UI.
