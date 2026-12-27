# Auto Survival Engine

A local-first desktop automation workspace for the Auto Survival YouTube channel.

## Current foundation
- React + TypeScript dashboard in a Tauri 2 Windows desktop shell.
- FastAPI local service and SQLite persistence for settings, projects, and jobs.
- Packaged desktop app is configured to start its bundled local API executable and stop it on exit.
- Persistent job lifecycle with cancellation, retry, and recovery of interrupted running records after restart.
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
- `GET /api/dashboard` — local project/job counts; YouTube metrics require OAuth integration.
- `GET/POST /api/automation/pause` — read and persist the pause preference.
- `GET/POST /api/projects` — list and create projects (`short`, `long`, `series`).
- `GET/POST /api/jobs` — list and enqueue work records.
- `POST /api/jobs/{job_id}/status` — update lifecycle state (administrative/testing endpoint).
- `POST /api/jobs/{job_id}/cancel` — mark queued or active records cancelled.
- `POST /api/jobs/{job_id}/retry` — reset failed/cancelled records to queued.

Job kinds are currently `research`, `script`, `images`, `voiceover`, `video`, and `publish`. The queue is persistent, but there is not yet a worker that executes these jobs or AI handlers that create content. A running record found on startup is returned to queued with a recovery note; this is record recovery, not proof that interrupted work can resume from its last internal step.

## Windows installer
See backend/BUILD_WINDOWS.md. Build backend/dist/ase-api.exe with PyInstaller on Windows before running the Tauri installer build. A Windows installer build has not been verified.

## Current limitations
- Dashboard channel metrics are placeholders until YouTube OAuth and YouTube Analytics API integration.
- Pause prevents new jobs from being queued and blocks retries; it cannot pause an active process because the execution worker is not implemented.
- Competitor research, story generation, media generation, FFmpeg assembly, YouTube upload, and analytics learning are not implemented.
- Publishing should remain manual-approval by default.
- The app runs locally only while the computer is powered on, awake, and the desktop app is open.
- Never commit OAuth tokens, API keys, or other credentials.
