# Roadmap

This roadmap is intentionally staged. A feature is not considered complete until it is implemented and tested on Windows.

## Stage 0 — Foundation
- [x] Confirm local-laptop operating model
- [x] Establish repository and initial architecture
- [ ] Create runnable desktop shell and local API
- [ ] Add SQLite migrations and application settings
- [ ] Add structured logging, crash recovery, and global pause

## Stage 1 — Dashboard and content workspace
- [ ] Main dashboard with channel overview and recent activity
- [ ] Content calendar and pipeline states
- [ ] Story project workspace and Story Bible
- [ ] 100-day story workflow: generate in batches of 10, save checkpoints, resume safely
- [ ] Ten Shorts plus one long-form script export

## Stage 2 — Research and planning
- [ ] Competitor watchlist
- [ ] Collect and store publicly observable video/channel metrics
- [ ] Topic and format analysis with source links and collection timestamps
- [ ] Turn findings into testable content hypotheses

## Stage 3 — Production
- [ ] Provider adapter interface and model settings
- [ ] Script and narration generation
- [ ] Image/scene generation with character consistency controls
- [ ] Voice and sound asset management
- [ ] FFmpeg rendering, subtitles, thumbnails, and quality checks

## Stage 4 — YouTube connection and publishing
- [ ] OAuth connection flow
- [ ] Upload, metadata, thumbnail, playlist, and scheduling workflow
- [ ] Upload status tracking and retry handling
- [ ] Manual approval before publishing by default

## Stage 5 — Analytics and learning
- [ ] Import channel/video analytics through authorized APIs
- [ ] Track views, watch time, audience retention where available, and subscriber changes
- [ ] Compare content experiments over time
- [ ] Generate recommendations with evidence and confidence levels

## Stage 6 — Controlled autonomy
- [ ] User-defined publishing rules and schedule
- [ ] Per-task and monthly budget limits
- [ ] Auto-publishing opt-in
- [ ] Daily/weekly performance reports
- [ ] Recovery tests for interrupted jobs and laptop restarts

## Acceptance principles

- No feature is described as working until code and tests demonstrate it.
- No paid provider is activated without explicit configuration.
- The application must show what it is doing, why it is doing it, and how to stop it.
