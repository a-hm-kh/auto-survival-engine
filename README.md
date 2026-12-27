# Auto Survival Engine

A local-first Windows desktop application for operating the Auto Survival YouTube channel.

## Product goals

- A polished dashboard for channel health, content pipeline, publishing, competitor research, and analytics.
- A resumable production workflow with persistent project state and story continuity.
- Human approval by default for publishing; unattended publishing must be explicitly enabled.
- Local execution on the owner's laptop, with visible background jobs, errors, and resource usage.
- Budget-aware integrations: prefer free/local tools where practical; paid services remain opt-in.

## Planned architecture

- Desktop shell: Tauri
- UI: React + TypeScript
- Local service: Python + FastAPI
- Storage: SQLite initially
- Media pipeline: FFmpeg
- YouTube: Data API and Analytics API
- Background work: persistent jobs with retry and resume support

## Current status

Bootstrap and architecture work only. Video generation, channel connection, analytics ingestion, and publishing are not implemented yet.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/ROADMAP.md](docs/ROADMAP.md).

## Security

- Never commit OAuth tokens, API keys, or credentials.
- Use OAuth and least-privilege scopes.
- Keep manual approval enabled until the owner explicitly enables auto-publishing.
- Add per-job cost limits and a global pause switch before paid generation integrations.
