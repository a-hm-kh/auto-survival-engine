# Local API

## Development

From the `backend` directory:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
uvicorn app.main:app --reload --host 127.0.0.1 --port 8765
```

Health check: http://127.0.0.1:8765/api/health

Run tests:

```powershell
pytest
```

The API binds to localhost only. Do not expose it to the LAN or public internet by default.


## Voiceover and sound design

Voiceover generation uses Edge TTS and requires an internet connection. Sound effects are generated locally as lightweight procedural WAV ambience/effects; no GPU or model download is required.

To mix the effects with narration, install a Windows FFmpeg build that includes both `ffmpeg.exe` and `ffprobe.exe`, add its `bin` directory to the Windows PATH, then restart the desktop app. Verify in PowerShell:

```powershell
ffmpeg -version
ffprobe -version
```

In Content Studio, approve all ten days, generate the voiceover batch, then choose **Add sound effects**. The mixer exposes narration and effects gain sliders in Content Studio. Effects are server-limited to no more than 35% of narration gain (at least about 9 dB lower), automatically ducked while speech is present, and passed through a peak limiter. Changing either slider causes the existing batch to be remixed from the preserved source tracks. Original voice MP3s, effect WAVs, mixed MP3s, and a JSON manifest are retained under the local AutoSurvivalEngine project folder.
