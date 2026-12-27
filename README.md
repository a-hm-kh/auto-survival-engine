# Auto Survival Engine

A local-first Windows desktop application for operating the Auto Survival YouTube channel.

## Current foundation

- React + TypeScript dashboard preview
- Tauri 2 Windows desktop shell configuration
- FastAPI local service with health, dashboard, jobs, and automation-state endpoints
- SQLite persistence foundation for settings, jobs, and content projects
- CI workflow for backend tests and frontend production build

This is an early development build. The YouTube connection, real analytics, competitor collection, story generation, media rendering, managed background worker, and upload/publishing workflow are not implemented yet. Dashboard metrics are placeholders until those integrations exist.

## Planned architecture

- Desktop shell: Tauri
- UI: React + TypeScript
- Local service: Python + FastAPI
- Storage: SQLite
- Media pipeline: FFmpeg
- YouTube: Data API and Analytics API
- Background work: persistent jobs with retry and resume support

## Run the UI preview

From the frontend directory:

```powershell
npm install
npm run dev
```

## Run the local API

From the backend directory:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

Health endpoint: http://127.0.0.1:8765/api/health

## Build the Windows desktop shell

Install Node.js LTS, Rust stable, Microsoft C++ Build Tools, and WebView2. Then from the frontend directory:

```powershell
npm install
npm run tauri dev
```

Create an installer with npm run tauri build.

The Tauri shell currently hosts the dashboard. Starting and supervising the Python API as a managed desktop sidecar is a subsequent integration task.

## Security

- Never commit OAuth tokens, API keys, or credentials.
- Use OAuth and least-privilege scopes.
- Keep manual approval enabled until the owner explicitly enables auto-publishing.
- Add per-job cost limits and a global pause switch before paid generation integrations.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/ROADMAP.md](docs/ROADMAP.md).
