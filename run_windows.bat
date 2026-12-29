@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating Python environment...
  py -3.11 -m venv .venv
  if errorlevel 1 py -3 -m venv .venv
)
call ".venv\Scripts\activate.bat"
echo Installing required packages...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo.
  echo FFmpeg is required for MP4 export.
  echo Install FFmpeg and add its bin folder to PATH, then run this file again.
  echo The studio can open without FFmpeg, but rendering will not work.
  pause
)
echo Starting Auto Survival Engine at http://127.0.0.1:8765
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8765"
python -m backend.app.main
pause
