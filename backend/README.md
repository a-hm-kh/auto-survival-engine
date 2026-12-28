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


## Scene and shot-list planning

After all ten days in a batch are approved, use **Build shot lists** in Content Studio. The local planner creates and persists a scene breakdown for each day, aligning narration segments with the existing visual prompts. Each shot includes a stable scene ID, shot type, estimated duration, transition hint, and a suggested sound cue (rain, fire, water, footsteps, wind, impact, heartbeat, radio static, or low ambience). Plans can be retrieved from `GET /api/projects/{project_id}/scene-plans?batch=1`.

This stage is a production plan only: it does not generate image files or claim that visual assets exist. Image-provider integration and FFmpeg video assembly are separate upcoming stages.


## Image generation

Image generation is an optional hosted provider integration. The backend currently supports an OpenAI Images API-compatible `/images/generations` endpoint that returns `b64_json` or a downloadable image URL. Copy the root `.env.example` to `%LOCALAPPDATA%\\AutoSurvivalEngine\\.env` (create the folder if needed), then configure the following values in that private file:

```dotenv
ASE_IMAGE_BASE_URL=https://api.openai.com/v1
ASE_IMAGE_MODEL=your-image-model
ASE_IMAGE_API_KEY=your-secret-key
```

Keep the model blank to disable image generation. Never commit a real API key. Provider pricing, model availability, aspect-ratio support, and response compatibility depend on the provider; image generation may incur charges. The initial adapter requests 1024×1024 images and adds the Story Bible protagonist, setting, and visual style to each prompt. Prompt text helps continuity but does not guarantee pixel-identical characters across shots; reference-image conditioning and video-specific 16:9 rendering are future improvements.

Once all ten days are approved and shot lists exist, use **Generate images** in Content Studio. The worker saves each image as it finishes and updates the shot list, so retries skip existing non-empty image files. Output and the batch manifest are stored under:

`%LOCALAPPDATA%\\AutoSurvivalEngine\\projects\\{project_id}\\batch-{NN}\\images`

No image model runs on the laptop itself; requests are sent to the configured provider over the internet.
