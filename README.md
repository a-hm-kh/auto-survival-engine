# Auto Survival Engine

A local-first Windows desktop application for researching, producing, publishing, and learning from an original English-language YouTube channel.

## Approved channel direction

- **Content:** hybrid educational storytelling — strange facts, real stories, science explained, hypothetical "What If?" scenarios, and history/mystery.
- **Visual identity:** simple original Stickman characters with minimal clothing, set inside lightweight stylized 3D/2.5D environments; story-specific objects and landmarks are selected or built to fit each script.
- **Language:** English narration and on-screen text for a global audience.
- **Formats:** Shorts and long-form, with Shorts used to test ideas and long-form used for topics that merit deeper treatment.
- **Editorial standard:** research-backed claims, transparent uncertainty, original scripts and assets.

The former fixed "100 Days" story format is not part of the approved channel strategy.

## Product goals

- A polished desktop dashboard for channel health, content pipeline, publishing, competitor research, niche intelligence, and analytics.
- A resumable production workflow with persistent project state and asset/story continuity.
- A script-to-video production engine prioritizing research, story breakdown, scene-specific visuals, voice-over timing, sound design, editing, thumbnail concepts, and FFmpeg rendering. Stickman animation is a simple supporting layer.
- Human approval by default for scripts, final renders, and publishing; unattended publishing must be explicitly enabled.
- Local execution on the owner's Windows laptop, with visible background jobs, errors, and resource usage.
- Budget-aware integrations: prefer free/local tools where practical; paid services remain opt-in.

## Planned architecture

- Desktop shell: Tauri
- UI: React + TypeScript
- Local service: Python + FastAPI
- Storage: SQLite initially
- Visuals: simple deterministic Stickman renderer + lightweight stylized 3D/2.5D environments + procedural diagrams/maps/objects + reviewed generated/reference assets
- Media pipeline: FFmpeg
- YouTube: Data API and Analytics API
- Background work: persistent jobs with retry, pause, cancellation, and resume support

## Specifications and implementation notes

- [Channel strategy](docs/CHANNEL_STRATEGY.md)
- [Visual production direction](docs/VISUAL_PRODUCTION_DIRECTION.md)
- [Minimal Stickman video engine](docs/STICKMAN_VIDEO_ENGINE.md)
- [Character and motion foundation](docs/STICKMAN_FOUNDATION.md)
- [Scene and timeline engine](docs/SCENE_TIMELINE.md)
- [Illustrated asset library and SVG export](docs/ASSET_LIBRARY_EXPORT.md)
- [Character expressions and performance](docs/CHARACTER_EXPRESSIONS.md)

## Research, competitor intelligence and scriptwriting

The studio now has four research workflows:

- **Competitor intelligence:** samples public YouTube search results, ranks sampled videos by views, and aggregates the sampled views per channel. This is not private competitor analytics and does not reveal retention, revenue, subscriber conversion, or the full channel catalogue.
- **Research and source assessment:** Tavily discovers web sources; Gemini reviews returned source excerpts, classifies claims and identifies evidence gaps. Source links are returned alongside the assessment. AI classifications are provisional: open primary sources and manually review important claims before publishing.
- **Research-backed scriptwriter:** accepts a topic/title, researches it first, then drafts an English Short or long-form script with source markers, source notes and unresolved facts. Generated scripts remain editable and require human approval.
- **Topic-demand signals:** samples YouTube videos published in the previous 90 days, compares six channel pillars, and asks Gemini to propose original topic opportunities from the observed titles and view signals. This is directional evidence, not search volume or a prediction of future views.
- **Channel publishing and learning:** Google OAuth connection, resumable MP4 upload, YouTube-side scheduled publishing, recent channel video management, channel Analytics sync, daily snapshots, and upload weekday/hour recommendations from the channel's own historical results.

### Thumbnail performance learning

The studio records the thumbnail variant only after you manually apply it to a video.
You can import the channel's official YouTube Reporting API `channel_reach_basic_a1`
CSV report in **Channel & Publishing → Thumbnail performance learning**. The importer
stores daily thumbnail impressions and impression CTR locally and shows weighted
descriptive comparisons by applied variant. It requires the report columns
`video_id`, `date`, `video_thumbnail_impressions` and
`video_thumbnail_impressions_ctr`.

Reach data is provided by the YouTube Reporting API as bulk daily reports, not by the
targeted Analytics API. The studio can create the Reporting API job, download available reports and import them
automatically; the daily background worker repeats this while the studio is running.
The first report may take up to 48 hours to appear. Manual CSV import remains available
as a fallback. The ledger is stored in `private_data/thumbnail_learning.sqlite3`.
A variant needs at least 5,000 impressions and three distinct videos before it is
marked as meeting the initial sample threshold. These comparisons are not randomized
A/B tests: topic, title, audience, traffic source and video age can confound results.
No thumbnail is selected or changed automatically.

### Integrations and API keys

Open **Integrations & API keys** in the studio. The first supported API-key providers are:

| Provider | Used for | Required |
|---|---|---|
| Google Gemini API | Research synthesis and script writing | Yes for AI assessment and writing |
| YouTube Data API v3 | Competitor sampling and topic-demand signals | Yes for YouTube analysis |
| Tavily Search API | Web source discovery | Yes for research and script generation |

### YouTube channel publishing (separate OAuth connection)

Uploading and private channel analytics require Google OAuth; a YouTube API key is only used for public data. In Google Cloud, enable **YouTube Data API v3**, **YouTube Analytics API**, and **YouTube Reporting API**, configure the OAuth consent screen, and create an OAuth client of type **Web application**. Add this exact authorized redirect URI: `http://127.0.0.1:8765/api/youtube/oauth/callback`. Enter the OAuth client ID and secret in **Channel & Publishing**, save them, then connect the Google account that owns the channel and approve the requested scopes. During OAuth app testing, add the channel owner's Google account as a test user. Important: while an External OAuth app remains in Testing, Google expires its authorizations and refresh tokens after 7 days for these YouTube scopes. That is fine for a short connection test but not reliable long-term automation. For continuous use, publish the OAuth app to Production and complete any Google verification required for the requested sensitive scopes. Google can still revoke refresh tokens, and the app will then ask you to reconnect.

The requested scopes are `youtube.upload`, `youtube.force-ssl` (for editing video metadata), `youtube.readonly`, and `yt-analytics.readonly`. Tokens and OAuth client credentials are stored in the OS credential vault, not in the repository or workspace. The channel page can upload a rendered MP4 using resumable upload and schedule it with YouTube's `publishAt` field. An optional second switch can automatically upload every newly rendered video and choose the next learned slot; both switches must be enabled. For a new channel without enough history, a creator-selected fallback schedule can be supplied until enough repeated posting slots have been measured. YouTube keeps the scheduled video private and handles publication at the scheduled time; the local computer does not need to stay on after the upload and schedule are accepted. Scheduled uploads are blocked unless the owner explicitly enables the auto-publishing switch. Uploading itself requires the studio to remain open until the transfer finishes.

The learning sync reads daily channel views, watch time, average view duration and subscribers gained, plus video-level performance. It stores dated snapshots in `private_data/channel_learning.sqlite3` and compares public videos by weekday/hour in the selected IANA timezone. Recommendations require at least three public videos in a time slot. They are directional correlations, not causal proof or a direct YouTube viewer-online heatmap. A background sync runs daily while the local studio is running; manual sync is also available. Google OAuth/API quota, consent-screen status and account permissions remain subject to Google's controls.

Keys are saved through Python Keyring to the operating-system credential store (Windows Credential Manager on Windows). The API returns only whether a provider is configured, never the saved key. Keys are not written to the project workspace or Git repository. The local service binds to `127.0.0.1` and rejects browser API requests from other origins. Do not paste keys into issue reports or source files.

The app does not create accounts or purchase credits. Provider quotas, pricing and free-tier limits are controlled by each provider. Create keys in each provider's own console and enter them in the Integrations page.

**Research limitations:** source discovery currently uses search excerpts returned by Tavily; it does not yet download and parse every full article or independently establish primary-source authority. Gemini can misclassify evidence or hallucinate, so its labels are decision support rather than proof. YouTube search ranking and views are incomplete samples; the current demand module does not use Google Trends or keyword-volume data.

## Thumbnail generation\n\nEvery successful render now attempts to create three 1280×720 PNG thumbnail concepts (curiosity, contrast, and minimal) from the project title and its strongest scene direction. The concepts are displayed in the studio and can be downloaded for review. This first implementation is a lightweight deterministic Pillow composition, not a generative image model. The studio lets you review the three layouts and apply a selected PNG to a video on your connected channel. Upload is explicit per video and validates image dimensions, file size, and channel ownership. The studio also imports official YouTube Reporting API reach reports (automatically when available, or manually by CSV), tracks which variant was applied, and compares weighted CTR only after minimum evidence thresholds. These are descriptive comparisons, not randomized A/B-test conclusions. See [thumbnail performance learning](docs/THUMBNAIL_LEARNING.md) and [thumbnail strategy](docs/THUMBNAIL_STRATEGY.md).\n\n## Current status

**First production session:** start with a short, well-sourced topic; review the research and script; edit scene directions and approve the blueprint; generate the English voice-over; listen to the full narration; render MP4/SRT; inspect the complete video and all three thumbnail options; only then upload or schedule it. Keep auto-upload and auto-publish disabled until a manual upload has succeeded and you understand the channel settings.


**Implemented:** local integration management for Gemini, YouTube Data API and Tavily; competitor video sampling; web-source discovery and AI-assisted claim assessment; research-first English script drafting; recent YouTube topic-demand sampling; Google OAuth for a creator-owned channel; resumable MP4 upload; YouTube-side scheduled publication with an explicit opt-in switch; optional automatic upload-after-render using the best learned next slot (a second explicit opt-in); recent channel video listing and title editing; channel Analytics synchronization; SQLite performance snapshots; learned weekday/hour posting recommendations, AI analysis of the creator's own video performance and posting history, a one-click next-slot suggestion, and a daily background learning worker while the studio is running; a deterministic narration-to-scene blueprint planner; scene-level visual intent and asset suggestions; a lightweight 2.5D-style scene preview renderer; Pillow-based portrait/landscape raster rendering; a local FastAPI browser studio; English neural voice-over generation through Edge TTS (internet required); automatic simple procedural scene sound cues plus optional music/effects audio-bed upload; FFmpeg MP4 assembly with voice-priority sidechain ducking and limiting; and SRT subtitle sidecars. A Windows launcher is provided.

**Important MVP limitations:** visual planning uses transparent keyword rules and manual scene-direction edits, not full AI story understanding. The visual renderer is a stylized 2D/2.5D fallback, not a general-purpose 3D modeller. Automatic effects currently use a small procedural cue palette (whoosh, mechanical impact, cinematic impact); uploaded effects are a continuous effects/ambience bed, not independently timed imported sound events. Voice-over requires internet access. Full primary-source extraction, robust source-authority scoring, Google Trends/search-volume integration, and private competitor analytics remain deferred. YouTube OAuth upload/scheduling and analytics sync are implemented but require the owner to configure Google Cloud OAuth credentials and complete a live authorization test.

**Automated tests:** unit and integration tests cover scene planning, preview/raster rendering, audio filter construction, narration timing alignment, YouTube OAuth scopes and state validation, scheduled upload safeguards and metadata, historical posting-time learning, local API routes, and (when FFmpeg is installed) actual MP4 export. GitHub Actions installs the declared dependencies and runs the full suite.

## 48-hour MVP release scope

The first release now includes a bounded research-to-script path (competitor sampling, web-source assessment, English script drafting and recent YouTube demand signals) alongside script-to-video production. Human approval remains required. Primary-source extraction, Google Trends/search-volume intelligence, private competitor analytics, advanced 3D modelling, and complex character animation remain deferred. YouTube publishing and channel-learning workflows are implemented but still require live OAuth setup and an actual channel upload/sync test.

The initial script planner is deterministic and transparent. It preserves narration and proposes visual categories from simple cues and optional per-scene visual notes. It is not an autonomous factual researcher or a universal image generator. The example workflow is:

```bash
python -m engine.production.cli examples/columbus_script.json output/columbus_blueprint.json
python -m unittest discover -s tests -v
```

The local studio runs the first end-to-end production path: script → scene plan → editable visual directions → neural voice-over → optional music/effects → MP4 + SRT. The result is a first-release visual template, not the final high-end art direction.

## Run the local studio on Windows

1. Install FFmpeg (for example, in PowerShell: `winget install --id Gyan.FFmpeg --exact`) and ensure its `bin` directory is on PATH.
2. Double-click `run_windows.bat`; it creates the Python environment, installs dependencies, starts the local API, and opens the studio in your browser.
3. If the browser does not open automatically, visit `http://127.0.0.1:8765`.

The first run installs Python dependencies. Voice-over generation requires an internet connection. Project files are stored locally under `workspace/`. This first release is a local browser-based studio launched by a Windows batch file, not yet a packaged native `.exe`.

## Run tests and demos

```bash
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m engine.stickman.demo
python -m engine.stickman.timeline_demo
```

The demos write SVG files in the current working directory.

## Security

- Never commit OAuth tokens, API keys, or credentials.
- Use OAuth and least-privilege scopes.
- Keep manual approval enabled until the owner explicitly enables auto-publishing.
- Add per-job cost limits and a global pause switch before paid generation integrations.

## Competitor thumbnail visual analysis

The Competitors workspace now displays public YouTube thumbnails and extracts lightweight pixel-level signals (dimensions, luminance, contrast, saturation, quadrant brightness and dominant colors) for up to 12 videos per search. Downloads are restricted to YouTube image hosts and capped at 5 MB. This does not perform OCR or face recognition and does not reveal competitor CTR, impressions, retention or revenue. Treat the results as descriptive research signals, not proof of what causes views. See [the detailed documentation](docs/COMPETITOR_THUMBNAIL_ANALYSIS.md).

## Thumbnail strategy and experiment planning

The Studio can build a conservative manual experiment plan from owned-channel reach reports and the latest public competitor thumbnail sample. It summarizes observed variants only when evidence thresholds are met, keeps competitor pixel patterns descriptive, and never auto-replaces thumbnails. See [thumbnail strategy documentation](docs/THUMBNAIL_STRATEGY.md).
