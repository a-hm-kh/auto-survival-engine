# Build the Windows desktop backend

The desktop app starts a bundled local API process automatically. Build that process on Windows before creating the installer.

## Requirements
- Python 3.11 (64-bit)
- Node.js 22
- Rust stable with the MSVC toolchain
- Microsoft C++ Build Tools / Windows SDK

## Build the API executable
From the repository root in PowerShell:

    cd backend
    py -3.11 -m venv .venv
    .\\.venv\\Scripts\\Activate.ps1
    python -m pip install --upgrade pip
    pip install -e .
    pip install pyinstaller
    pyinstaller --noconfirm ase-api.spec
    cd ..

This creates backend/dist/ase-api.exe. It binds only to 127.0.0.1:8765 and stores SQLite under the current Windows user's local application data directory.

## Build the desktop installer

    cd frontend
    npm install
    npm run build
    npm run tauri -- build

The installer is generated under frontend/src-tauri/target/release/bundle/nsis.

## Important
- The API executable is a bundled resource, not a cloud service. It runs only while the desktop app is open and the computer is awake.
- The installer build requires the backend executable to exist first.
- This change has not been validated by a Windows installer build. Run these commands on Windows before distributing it.
