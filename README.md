# Auto Survival Engine

A local-first desktop automation workspace for the Auto Survival YouTube channel.

## Current foundation
- React + TypeScript dashboard in a Tauri 2 Windows desktop shell.
- FastAPI local service and SQLite persistence for settings, projects, jobs, story bibles, and story-day drafts.
- Persistent job lifecycle records with atomic claiming, progress updates, cancellation checks, explicit retry, and recovery of interrupted running records after restart.
- Async background worker starts and stops with the local API; it only claims job types with registered handlers.
- Story Bible fields for setting, protagonist, survival rules, tone/style, and continuity notes.
- 100-day story storage, automatically grouped into ten batches of ten days; each day stores narration, visual prompts, and review status.
- GitHub Actions workflow for backend tests and frontend build.

## Development
Backend (from backend/):

    python -m venv .venv
    pip install -e ".[dev]"
    uvicorn app.main:app --host 127.0.0.1 --port 8765 --reload
    pytest

Frontend (from frontend/):

    npm install
    npm run dev
    npm run build

## Local API endpoints
- `GET /api/health` — service health and version.
- `GET /api/worker` — worker process state and registered handler names.
- `GET /api/dashboard` — local project/job counts; YouTube metrics require OAuth integration.
- `GET/POST /api/automation/pause` — read and persist the pause preference.
- `GET/POST /api/projects` — list and create projects (`short`, `long`, `series`).
- `GET/PUT /api/projects/{project_id}/story-bible` — read or save the project's continuity bible.
- `GET /api/projects/{project_id}/story-days?batch=1` — list saved days, optionally filtered to one of ten batches.
- `PUT /api/projects/{project_id}/story-days/{day_number}` — create or update a day (1–100), including narration, visual prompts, and review status.
- `GET/POST /api/jobs` — list and enqueue work records.
- `POST /api/jobs/{job_id}/status` — update lifecycle state (administrative/testing endpoint).
- `POST /api/jobs/{job_id}/cancel` — mark queued or active records cancelled.
- `POST /api/jobs/{job_id}/retry` — reset failed/cancelled records to queued.

Job kinds are currently `research`, `script`, `images`, `voiceover`, `video`, and `publish`. The worker framework is active, but no handlers are registered yet, so queued jobs remain queued rather than being falsely marked complete. A handler must be explicitly connected before its job kind can execute. Handler failures are recorded as failed and require an explicit retry. A running record found on startup is returned to queued with a recovery note; this is record recovery, not proof that interrupted work can resume from its last internal step.

## Windows installer
See backend/BUILD_WINDOWS.md. Build backend/dist/ase-api.exe with PyInstaller on Windows before running the Tauri installer build. A Windows installer build has not been verified.

## Current limitations
- Story Bible and day drafts are persisted, but no AI model is connected to generate or improve them yet.
- The ten-day grouping is data organization; automatic creation of ten-day Shorts and the final long-form script is not implemented.
- Dashboard channel metrics are placeholders until YouTube OAuth and YouTube Analytics API integration.
- Pause prevents new jobs from being queued, retried, or claimed by the worker. It does not forcibly stop an already-running handler; handlers must check the cancellation callback.
- Competitor research, story generation, media generation, FFmpeg assembly, YouTube upload, and analytics learning are not implemented.
- Publishing should remain manual-approval by default.
- The app runs locally only while the computer is powered on, awake, and the desktop app is open.
- Never commit OAuth tokens, API keys, or other credentials.
