# Windows desktop shell

This folder contains the Tauri 2 native application shell.

## Prerequisites on Windows

- Node.js LTS and npm
- Rust stable toolchain
- Microsoft C++ Build Tools (MSVC)
- WebView2 Runtime

## Development

From `frontend`:

```powershell
npm install
npm run tauri dev
```

Create a Windows installer:

```powershell
npm run tauri build
```

The shell currently hosts the dashboard only. Starting and supervising the Python API as a managed sidecar is a separate integration task and is not wired yet.
