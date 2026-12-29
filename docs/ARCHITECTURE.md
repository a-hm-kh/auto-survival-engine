# Architecture

## Operating model

Auto Survival Engine is a local-first Windows desktop application. The laptop hosts the UI, local API, database, job runner, and media assembly. Network access is used only for external integrations such as YouTube and selected AI providers.

The app must remain useful without paid services. Provider integrations are adapters so models and services can be changed without rewriting the workflow.

## Components

1. **Desktop shell** — Tauri packages the app as a Windows desktop application and manages startup/window lifecycle.
2. **Dashboard UI** — React + TypeScript presents channel KPIs, content pipeline, jobs, competitor insights, settings, and logs.
3. **Local API** — FastAPI exposes typed local endpoints to the UI.
4. **Persistence** — SQLite stores projects, story bible, episodes, content assets, job state, settings, publishing records, and analytics snapshots.
5. **Job runner** — persistent jobs with explicit states, retries, cancellation, checkpoints, and resume after restart.
6. **Media pipeline** — FFmpeg assembles scenes, narration, music, captions, and exports.
7. **Integrations** — YouTube OAuth/API, analytics, competitor public-data collection, and pluggable AI providers.

## Core data domains

- Channel and connection status
- Content projects and channel strategy
- Story bible, characters, locations, continuity facts
- Story days, Shorts, long-form scripts
- Assets: prompts, images, audio, clips, thumbnails, rendered videos
- Jobs, progress events, errors, retry counts
- Publishing schedule and upload results
- Analytics snapshots and derived experiments
- Competitor channels/videos and observed public metrics
- Provider configuration and spending limits

## Autonomy and control

- Manual review is the default before publishing.
- Auto-publishing is a separate explicit setting, not an implicit behavior.
- A global pause switch must stop starting new work and safely checkpoint active jobs.
- Every job records its inputs, provider, model, timestamps, status, and estimated/actual cost when available.
- Failed jobs must preserve intermediate outputs and support retry from the last safe checkpoint.
- The system may learn from the user's own analytics; competitor analysis is limited to publicly observable information.

## Security

- OAuth tokens and API keys are stored outside source control, using OS-protected storage where practical.
- Never log access tokens, refresh tokens, or secrets.
- Request only the YouTube scopes needed for enabled features.
- Validate local API requests and bind the service to localhost by default.
- Provide export and deletion controls for local channel data.

## Initial implementation choice

Use SQLite for the first local release. Keep persistence behind repository/service interfaces so a future migration is possible. Avoid introducing Redis or a cloud database for a single-user laptop app unless measured workload requires it.
