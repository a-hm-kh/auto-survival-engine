# Auto Survival Engine

A local-first Windows desktop application for researching, producing, publishing, and learning from an original English-language YouTube channel.

## Approved channel direction

- **Content:** hybrid educational storytelling — strange facts, real stories, science explained, hypothetical "What If?" scenarios, and history/mystery.
- **Visual identity:** original minimal 2D Stickman animation; no 3D or photorealistic character pipeline.
- **Language:** English narration and on-screen text for a global audience.
- **Formats:** Shorts and long-form, with Shorts used to test ideas and long-form used for topics that merit deeper treatment.
- **Editorial standard:** research-backed claims, transparent uncertainty, original scripts and assets.

The former fixed "100 Days" story format is not part of the approved channel strategy.

## Product goals

- A polished desktop dashboard for channel health, content pipeline, publishing, competitor research, niche intelligence, and analytics.
- A resumable production workflow with persistent project state and asset/story continuity.
- A dedicated deterministic Stickman animation engine built around reusable vector rigs, motion clips, scene manifests, and FFmpeg.
- Human approval by default for scripts, final renders, and publishing; unattended publishing must be explicitly enabled.
- Local execution on the owner's Windows laptop, with visible background jobs, errors, and resource usage.
- Budget-aware integrations: prefer free/local tools where practical; paid services remain opt-in.

## Planned architecture

- Desktop shell: Tauri
- UI: React + TypeScript
- Local service: Python + FastAPI
- Storage: SQLite initially
- Animation: minimal 2D vector/SVG scene renderer with reusable character rigs and deterministic motion
- Media pipeline: FFmpeg
- YouTube: Data API and Analytics API
- Background work: persistent jobs with retry, pause, cancellation, and resume support

## Strategy and engine specifications

- [Channel strategy](docs/CHANNEL_STRATEGY.md)
- [Minimal Stickman video engine](docs/STICKMAN_VIDEO_ENGINE.md)

## Current status

The repository contains early workspace and niche-intelligence work. The approved channel strategy and animation-engine specification are now documented. The deterministic Stickman renderer, complete production pipeline, channel connection, analytics ingestion, and publishing workflow still require implementation and tests. Do not treat UI controls or planned integrations as implemented unless their backend behaviour and tests exist.

## Security

- Never commit OAuth tokens, API keys, or credentials.
- Use OAuth and least-privilege scopes.
- Keep manual approval enabled until the owner explicitly enables auto-publishing.
- Add per-job cost limits and a global pause switch before paid generation integrations.
