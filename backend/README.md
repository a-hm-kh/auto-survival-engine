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


## Vertical video rendering

Install FFmpeg and FFprobe on Windows and make both available on PATH. After approving all ten days in a batch, complete the voiceover, shot-list, and image-generation stages. Then queue:

`POST /api/projects/{project_id}/render-video?batch=1`

The worker renders ten **separate daily clips** in vertical 1080×1920, 30 fps H.264/AAC MP4. Each clip uses its planned still images, scales/crops them to the vertical frame, and allocates shot duration in proportion to narration-segment word counts across the measured voiceover duration. The mixed narration/effects track is used when its soundscape manifest exists; otherwise the original voiceover is used. A sidecar SRT subtitle file is generated for each clip. Rendering is incremental and resumable; a clip is reused only when its recorded input file sizes and modification times still match.

Outputs are stored in:

`%LOCALAPPDATA%\\AutoSurvivalEngine\\projects\\{project_id}\\batch-{NN}\\video`

Use `GET /api/projects/{project_id}/videos?batch=1` to list outputs and `GET /api/projects/{project_id}/videos/{video_name}?batch=1` to stream an MP4 preview. This stage deliberately does **not** claim to create the final ten-day batch Short or the 8–10 minute long-form video. Those need their own editorial summary scripts and assembly workflow; concatenating ten daily narrations would not produce the intended Short.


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

## Editorial scripts: batch Shorts and full story

Once all ten days in a batch are approved, Content Studio can queue **Write batch Short script**. The editorial writer uses the approved day narrations and Story Bible to produce one independent English, second-person recap per batch, targeting 105–125 words (approximately 45–60 seconds), with 6–8 visual beats. It is saved at:

`%LOCALAPPDATA%\\AutoSurvivalEngine\\projects\\{project_id}\\editorial\\batch-{NN}\\short-script.json`

After all 100 story days are approved, **Write 8–10 min film script** creates one chronological, compressed adaptation using the 100-day story outline. It targets 1,050–1,250 words and 12–18 visual beats, and is saved as:

`%LOCALAPPDATA%\\AutoSurvivalEngine\\projects\\{project_id}\\editorial\\long-script.json`

Both tasks use the configured OpenAI-compatible LLM provider and require `ASE_LLM_MODEL`; the application must be restarted after changing provider configuration. Generated scripts are validated for word count and visual-beat structure before being saved. The prompts explicitly constrain the model to the approved story canon; nevertheless, review the resulting script before production. These endpoints generate editorial text only: dedicated summary voiceover and final assembled Short/long-form video rendering are subsequent production stages.
