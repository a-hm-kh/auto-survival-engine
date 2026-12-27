# Auto Survival Engine

A local-first desktop automation workspace for the Auto Survival YouTube channel.

## Current foundation
- React + TypeScript dashboard, packaged in a Tauri 2 Windows desktop shell.
- FastAPI local service and SQLite persistence for settings, jobs, and content projects.
- Packaged desktop app starts its bundled local API executable and stops it when the app exits.
- Dashboard API connection status and persistent automation pause preference.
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

## Windows installer
See backend/BUILD_WINDOWS.md. Build backend/dist/ase-api.exe with PyInstaller on Windows before running the Tauri installer build. A Windows installer build has not been verified in CI.

## Current limitations
- Dashboard channel figures are placeholders until YouTube OAuth and YouTube Analytics API integration is implemented.
- Pause currently persists a preference only. There is no worker engine yet, so it does not pause active content-generation work.
- Competitor research, story generation, media generation, FFmpeg assembly, YouTube upload, and analytics learning are not implemented yet.
- Publishing should remain manual-approval by default until upload and safety checks are implemented.
- The app runs locally only while the computer is powered on, awake, and the desktop app is open. Sleep, hibernation, or shutdown stops automation.
- Never commit OAuth tokens, API keys, or other credentials.
