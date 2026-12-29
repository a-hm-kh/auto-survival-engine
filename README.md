# Auto Survival Engine

A local-first, niche-led YouTube intelligence and content operations workspace.

## Strategic direction (current)

The previous 100-day survival-story concept is retired as the active product direction. The application is being redesigned to research the global English-language YouTube market, compare Shorts and long-form opportunities, validate a niche, and only then build a repeatable content operation around the selected audience.

The approved research profile is:
- Market: global.
- Language: English.
- Formats: YouTube Shorts and long-form.
- Risk profile: balanced.
- Niche choice: not predetermined; the engine must compare evidence before recommending one.

The first implementation stage adds **Niche Intelligence**:
- Ten broad niche hypotheses across unrelated categories, not just survival.
- Public YouTube search and video statistics for an initial scan.
- Transparent provisional demand and competitive-opportunity signals.
- Local persistence of scan history.
- Explicit sample-bias, quota, and data-availability warnings.
- Independent monthly English Wikipedia pageviews for ten mapped topics, with recent three-month and year-over-year comparisons; unavailable provider data is shown as unavailable rather than fabricated.
- No automatic niche lock-in.

This first pass is deliberately not called a deep market verdict. It uses one broad query per candidate and a small view-ranked sample. Multi-query deep dives, exploratory sub-niche validation, independent trend proxies, commercial-language observations, production repeatability proxies, and sampled competitor/topic comparisons are implemented as subsequent evidence layers. Validated monetization, production-cost benchmarking, and calibrated market-wide scoring remain future work. The engine must not infer competitor RPM, revenue, retention, CTR, or subscriber conversion from public views.

The independent trend endpoint (`GET /api/intelligence/trends?months=24`) uses the Wikimedia Pageviews REST API. It reports monthly English Wikipedia article pageviews for one mapped article per broad niche, comparing the latest three complete months with the preceding three and with the same three-month period one year earlier. This is an independent public-attention proxy, not YouTube search volume, total audience size, purchase intent, or monetization evidence. A single article is an imperfect representation of a broad niche, and news or events can move its traffic. Provider failures are returned as unavailable, and missing individual months remain unknown; neither is converted into zero-growth claims. The endpoint does not require YouTube OAuth, but does require internet access. Each successful fetch is saved locally in a separate trend-history table (retaining the latest 50 runs); `GET /api/intelligence/trends/history?limit=20` restores prior scans without mixing them into YouTube niche-scan history.

Commercial-language evidence is collected separately for first-pass, deep-dive, and sub-niche samples. The engine checks sampled public video titles and descriptions for explicit sponsorship/paid-partnership, affiliate, discount-code, pricing, review/comparison, product/service, and purchase-action language. It reports per-marker video counts and sample shares, plus description coverage. These are keyword observations only: they do not verify a sponsorship or affiliate relationship, establish buyer intent, reveal actual sales, or estimate RPM/revenue. Missing markers are not evidence that a niche cannot monetize.

Production repeatability evidence is also reported for first-pass, deep-dive, and sub-niche samples: date coverage, sampled videos published in the last 90 and 180 days, active publication months in the last 180 days, distinct channels, top-three-channel sample concentration, and description/duration coverage. These are supply and sample-diversity proxies only. Search results are view-ranked and query-dependent; they do not prove the total addressable topic supply, a reliable publishing cadence, production hours or costs, availability/licensing of visuals, copyright clearance, or the user's ability to produce a format. The engine does not assign a production-feasibility score from these proxies.


Competitor comparison and observed content-opportunity signals are now included in the deep-dive result. The engine groups sampled videos by channel and reports each observed channel's sampled video count, median views/day, and strongest sampled title. It also flags a narrow set of recurring title topics that are above the overall sample median while appearing across relatively few sampled channels. These are exploratory leads only, not market gaps or proof of unmet demand; query bias and small samples can distort both channel rankings and apparent topic coverage. The UI displays the competitor comparison, candidate leads, and caveats.\n\nFirst-pass niche ordering now includes cross-scan consistency metadata from up to five earlier saved first-pass runs. Each candidate reports observation count, median exploratory score, score range, repeatability label, and ranking score. Deep-dive and sub-niche scans are excluded from this history comparison so different sample scopes are not mixed. With at least three observed first-pass scores, ranking blends 70% current score and 30% historical median, then applies a capped penalty for score range; before three observations the current score remains provisional and no repeatability claim is made. This is a robustness check only: repeated runs use the same broad query strategy and are not independent samples or statistical validation.\n\nA weighted exploratory opportunity assessment is now attached to first-pass, deep-dive, and sub-niche results. It combines five explicitly named proxy dimensions: public views/day demand (30%), sampled channel competition (20%), commercial-language prevalence (15%), observed recent supply/repeatability (15%), and above-sample-median topic leads with limited channel coverage (20%). Missing dimensions are excluded and remaining weights renormalized; the score is withheld unless at least five videos and three dimensions including demand and competition are available. Each displayed dimension includes its basis, and the result reports missing dimensions and weight coverage. These are not verified monetization or production-feasibility measures and the weighted score is only for prioritizing further research—not forecasting, estimating revenue, or automatically selecting a niche.\n\nEvidence confidence is separate from the provisional opportunity score. It now reflects sample size, distinct channel count, and coverage of publication dates and views/day: high requires at least 40 videos, 10 channels, and 80% coverage; medium requires at least 15 videos, 5 channels, and 60% coverage; otherwise it is low. These are internal evidence-quality labels, not statistical confidence intervals or guarantees of representativeness.


## Current foundation
- React + TypeScript dashboard and functional Content Studio in a Tauri 2 Windows desktop shell; create series projects, edit Story Bible fields, select batches, and review saved day drafts.
- FastAPI local service and SQLite persistence for settings, projects, jobs, story bibles, and story-day drafts.
- Persistent job lifecycle records with atomic claiming, progress updates, cancellation checks, explicit retry, and recovery of interrupted running records after restart.
- Async background worker starts and stops with the local API; story generation and voiceover handlers are registered.
- Story handler: continuity-aware English story generation for a selected ten-day batch, saving each completed day immediately for recovery.
- Voiceover handler: generates one English MP3 per approved day using Edge TTS, with an incremental manifest for recovery.
- Story Bible fields for setting, protagonist, survival rules, tone/style, and continuity notes.
- 100-day story storage, automatically grouped into ten batches of ten days; each day stores narration, visual prompts, and review status.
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
- `GET /api/worker` — worker process state, registered handler names, and story-generation readiness.
- `GET /api/intelligence/trends/history?limit=20` — saved independent Wikimedia trend scans (latest 50 retained).
- `POST /api/projects/{project_id}/generate-batch?batch=1` — queue one ten-day story batch (1–10), after a Story Bible and model configuration exist.
- `POST /api/projects/{project_id}/voiceover?batch=1` — queue ten MP3 voiceovers after all ten days in the batch are approved.
- `GET /api/dashboard` — local project/job counts; YouTube metrics require OAuth integration.
- `GET/POST /api/automation/pause` — read and persist the pause preference.
- `GET/POST /api/projects` — list and create projects (`short`, `long`, `series`).
- `GET/PUT /api/projects/{project_id}/story-bible` — read or save the project's continuity bible.
- `GET /api/projects/{project_id}/story-days?batch=1` — list saved days, optionally filtered to one of ten batches.
- `PUT /api/projects/{project_id}/story-days/{day_number}` — create or update a day (1–100), including narration, visual prompts, and review status.
- `GET/POST /api/jobs` — list and enqueue work records.
- `POST /api/jobs/{job_id}/status` — update lifecycle state (administrative/testing endpoint).
- `POST /api/jobs/{job_id}/cancel` — mark queued or active records cancelled.
- `POST /api/jobs/{job_id}/retry` — reset failed/cancelled records to queued.

Job kinds include `research`, `script`, `short_script`, `long_script`, `images`, `voiceover`, `sound_effects`, `video`, `editorial_voiceover`, and `publish`. Handlers are registered only for implemented/configured workflows; unavailable provider-backed jobs remain unavailable rather than being falsely marked complete. Handler failures are recorded as failed and require an explicit retry. A running record found on startup is returned to queued with a recovery note; this is record recovery, not proof that interrupted work can resume from its last internal step.

## Configure story generation

The app supports local Ollama or any OpenAI-compatible chat-completions endpoint. It does not include a paid API key or silently send story data anywhere.

1. Install and start Ollama locally, or choose a hosted OpenAI-compatible provider.
2. Copy `.env.example` to `%LOCALAPPDATA%\AutoSurvivalEngine\.env` on Windows (create the folder if needed).
3. Set `ASE_LLM_MODEL` to an installed model name. The default local endpoint is `http://127.0.0.1:11434/v1`.
4. For a hosted provider, set `ASE_LLM_BASE_URL`, `ASE_LLM_MODEL`, and `ASE_LLM_API_KEY` in that private file.
5. Restart the desktop app. `/api/worker` should report `story_generation_configured: true`.

The story generator requests structured JSON, validates all requested day numbers and required fields, then saves each day with review status. If generation stops partway through, retrying the same batch requests only missing days. The model's continuity update is appended to the Story Bible. Model quality, speed, and cost depend on the model/provider you select; a local model uses your own computer and may be slow on CPU-only hardware.

## Voiceover production

Review the ten generated days in Content Studio and approve each one. The voiceover action is enabled only when all ten days are approved. The worker uses Edge TTS with the `en-US-GuyNeural` voice and creates one MP3 per day plus a `manifest.json` under `%LOCALAPPDATA%\\AutoSurvivalEngine\\projects\\{project_id}\\batch-{NN}\\voice`. Edge TTS uses Microsoft's online speech service; it is not offline TTS. Generated audio is stored locally. If a voice request fails partway through, retrying skips already-created MP3 files.

## Windows installer
See backend/BUILD_WINDOWS.md. Build backend/dist/ase-api.exe with PyInstaller on Windows before running the Tauri installer build. A Windows installer build has not been verified.

## Current limitations
- Story generation is implemented through a configurable OpenAI-compatible endpoint, but it remains unavailable until the user configures a local or hosted model.
- Voiceover generation requires internet access to Microsoft's Edge TTS service; generated MP3 files are not combined into a video yet.
- The 10-batch story structure, editorial Short/film scripts, voiceovers, and final video assembly are implemented; actual production still requires configured providers and generated source assets.
- Dashboard overview metrics remain placeholders; the Settings screen can now connect YouTube read-only and fetch a real 28-day analytics summary.
- Pause prevents new jobs from being queued, retried, or claimed by the worker. It does not forcibly stop an already-running handler; handlers must check the cancellation callback.
- Public YouTube competitor research is implemented: query-based video discovery, public video/channel statistics, title-term frequency, views-per-day estimates, and locally saved research history. The Analytics & Learning workspace now retrieves own-channel video-level metrics, stores report snapshots, and generates cautious within-channel recommendations. YouTube upload remains unimplemented. Image generation and FFmpeg assembly require configured providers and local FFmpeg.
- Publishing should remain manual-approval by default.
- The app runs locally only while the computer is powered on, awake, and the desktop app is open.
- Never commit OAuth tokens, API keys, or other credentials.


## Editorial scripts and dedicated voiceovers

After approving the ten source days, generate a 105–125 word batch recap or, after approving all 100 days, generate the 1,050–1,250 word long-form film narration. The editor saves the script and its visual beats separately from the daily narration.

- `POST /api/projects/{project_id}/editorial/short-script?batch=1` and `GET` create/read a batch Short script.
- `POST /api/projects/{project_id}/editorial/long-script` and `GET` create/read the 8–10 minute film script.
- Review the saved script before requesting its dedicated voiceover.
- `POST /api/projects/{project_id}/editorial/short-voiceover?batch=1` generates `short-voice.mp3`.
- `POST /api/projects/{project_id}/editorial/long-voiceover` generates `long-voice.mp3`.
- Corresponding GET endpoints return the current voiceover manifest and an audio preview URL. The preview is considered current only while its source narration hash matches the saved script.
- Editorial voiceovers use the same online Edge TTS voice as daily narration. They are resumable and regenerated when the script text changes.

These endpoints generate audio only. They do not yet assemble the ten batch Shorts or the final 8–10 minute film, and they do not upload or publish anything to YouTube.


## Final editorial video assembly

Once a batch Short script and its dedicated editorial voiceover are ready, use **Assemble final batch Short** in Content Studio. The assembler selects one representative generated scene image from each of the ten days, keeps the day order, uses the editorial recap MP3 as the only audio track, and renders one vertical 1080×1920 H.264/AAC MP4. It also writes an SRT subtitle sidecar. This is the final batch Short, distinct from the ten daily draft clips.

Once the 100-day film script and its dedicated voiceover are ready, use **Assemble 8–10 min film**. The assembler selects one representative generated image from each of the 100 days in chronological order and renders a horizontal 1920×1080 film using the long-form editorial MP3. The video duration follows the actual voiceover duration; the script target is 1,050–1,250 words, so verify the resulting duration before publishing. Both outputs are incremental: an existing output is reused only when the script text, audio, and selected image file signatures still match.

Endpoints:
- `POST /api/projects/{project_id}/editorial/short-video?batch=1` queues one final Short; `GET` returns its manifest and preview URL.
- `POST /api/projects/{project_id}/editorial/long-video` queues the full film; `GET` returns its manifest and preview URL.
- The corresponding `/file` endpoints stream the generated MP4.
- SRT sidecars are saved beside the MP4.

The visual-direction engine assigns each storyboard beat a rule-based scene type, shot framing, focal priority, composition, and camera-language brief. Those briefs are included in image-generation prompts, passed to the renderer to select per-scene camera movement, and saved in `visual-direction.json` and the production manifest. The current visual assembly still uses generated still images with a subtle pan/zoom effect, not AI-generated motion video. Rule-based direction does not guarantee identity continuity or semantic correctness; human review is required. The pilot pipeline now changes procedural ambience by scene using the scene description and its aligned narration group, then ducks the effect bed under the voice. These are generated ambience textures, not recorded Foley or sound-event detection. Subtitle timing is estimated from narration sentence word counts rather than forced-alignment timestamps. The 100-day film uses one representative still per day, not every generated shot. No upload or publication occurs automatically. FFmpeg and FFprobe must be installed locally; the actual Windows render must be tested on the user's laptop.


## YouTube read-only connection and analytics

The local API now supports a read-only Google OAuth connection. It requests only `youtube.readonly` and `yt-analytics.readonly`; it cannot upload, edit, or publish videos. Upload permission is intentionally not requested.

1. In Google Cloud Console, create/select a project and enable **YouTube Data API v3** and **YouTube Analytics API**.
2. Configure the OAuth consent screen and add your Google account as a test user if the app is in testing.
3. Create an OAuth client ID with application type **Desktop app**.
4. Add the client ID and secret to the private file `%LOCALAPPDATA%\\AutoSurvivalEngine\\.env` as `ASE_GOOGLE_CLIENT_ID` and `ASE_GOOGLE_CLIENT_SECRET`. Do not put real credentials in the repository.
5. Restart Auto Survival Engine. The local API callback is `http://127.0.0.1:8765/api/youtube/oauth/callback`; the OAuth client must allow the loopback redirect used by the local app.
6. Start authorization from the local API endpoint `POST /api/youtube/connect`, open the returned authorization URL, and approve read-only access. Check `GET /api/youtube/status` after the callback.
7. Request `GET /api/youtube/analytics?days=28` for daily views, estimated watch time, and subscribers gained.

OAuth tokens are stored through the operating system keyring (Windows Credential Manager on Windows), not in the project database or repository. Disconnect with `DELETE /api/youtube/connection`. The app needs internet access. Google may require OAuth verification or test-user configuration before wider distribution. Analytics are returned only after a real account connection; no demo values are presented as actual channel data.

This first integration does not upload videos or automatically change scripts. Competitor research and performance learning are separate read-only workspaces; their findings are recommendations for human review. YouTube Analytics can also have reporting delays and does not guarantee every metric is available for every channel/date range.


## Competitor research

Open **Competitor Research** in the dashboard after connecting YouTube in Settings. Enter one to three search phrases (one per line) and run research. The service uses the authorized YouTube Data API read-only connection to:

- Find public videos ranked by view count for each search phrase.
- Enrich results with public view/like/comment counts, duration, publish date, channel metadata, and thumbnail URL.
- Calculate views per day and an engagement ratio only when both likes and comments are publicly available.
- Summarize the result set with median views and frequent title terms.
- Save the latest 30 research runs in the local SQLite database so the results remain available after restart.

Endpoints:
- `POST /api/research/competitors` — body: `{"queries":["survival story","post apocalyptic survival"],"max_results":20}`; 1–3 phrases, 5–25 results per phrase.
- `GET /api/research/competitors?limit=10` — list saved research runs.

This is public competitor research, not access to competitor YouTube Studio. Competitor retention, CTR, revenue, watch time, and subscriber gains are private and are not retrieved. Search requests consume YouTube Data API quota (the search endpoint is quota-intensive); keep research runs focused and avoid repeatedly searching the same phrases. Research is manual/on-demand and does not yet automatically alter scripts or upload strategy. The app does not upload, edit, or publish videos.


## Analytics & Learning

After connecting the channel, open **Analytics & Learning** and select 7, 28, or 90 days. The local API requests video-level YouTube Analytics metrics (views, estimated watch time, average view duration, average view percentage, likes, comments, shares, and subscribers gained), then resolves video titles through the YouTube Data API.

- `GET /api/youtube/learning?days=28` returns the period summary, per-video metrics, ranked videos, learning signals, limitations, and recent snapshot history.
- Up to 200 videos are requested per report. The newest two days are excluded to reduce incomplete reporting.
- Up to 30 report snapshots are stored locally in SQLite. The dashboard shows the latest eight snapshot periods.
- Recommendations compare videos against the channel's own median metrics. A low sample size is explicitly marked low confidence.
- The system does not claim that a title, topic, or pacing caused a result. It highlights patterns to inspect; correlation is not causation.
- Competitor data remains public-only. Public competitor view counts are not directly compared with your own channel's private watch metrics because channel size, age, and publication timing differ.

This workspace does not automatically rewrite scripts, upload, or publish videos. The next step is to let you review a learning brief and deliberately choose whether to apply it to a new story batch.


### Opt-in learning-guided story batches

After running **Analytics & Learning**, and optionally **Competitor Research**, the Content Studio offers an unchecked option: **Use latest Analytics & Learning brief**.

When explicitly enabled, `POST /api/projects/{project_id}/generate-batch?batch=1&use_learning_brief=true` adds a deterministic brief from the latest locally saved channel analytics snapshot and latest public competitor research run to the story-generation prompt. It includes examples and creative hypotheses while preserving Story Bible continuity and anti-copying constraints. If no analytics snapshot exists, the job is rejected with a clear error instead of silently generating without evidence.

The brief does not fetch fresh metrics, does not alter the Story Bible, and does not guarantee growth. The checkbox is off by default; existing story generation remains unchanged unless the user opts in.


## Publishing queue (manual approval only)

The Publishing Queue can create a local review draft from an assembled final Short or long-form MP4. A draft stores its title, description, project, content type, local media reference, and review state in SQLite. The queue supports pending review, approval for manual upload, or rejection. Approved drafts can be previewed from the local application and then uploaded manually by the channel owner.

**This build does not upload or schedule videos on YouTube.** The current Google OAuth integration requests read-only YouTube and Analytics scopes only. No upload scope is requested, no upload endpoint exists, and approving a draft does not publish it. Adding direct uploads later requires a separate explicit authorization design, Google OAuth re-consent, upload quota handling, privacy review, and end-to-end testing against a test channel.

## Content calendar and release planning

The Content Calendar stores planned release dates for existing Publishing Queue drafts. Each planned time is validated as an ISO-8601 datetime with an explicit UTC offset and an IANA timezone; the database stores UTC plus the selected timezone name. Users can change or remove planned times, and rejected drafts cannot be scheduled. This is a local planning/reminder feature only: it does not create YouTube scheduled uploads, run background publication jobs, or upload content.

## Local Media Library

The Media Library scans the application's local project-media directory and indexes generated PNG/JPEG/WebP images, MP3/WAV audio, and MP4 videos. It supports filtering by project and media type, shows file size and modification date, and previews supported media in the desktop UI. Files are addressed through opaque SHA-256 identifiers; the API does not accept arbitrary filesystem paths. Resolved files must remain inside the configured projects directory, and unsupported file types are not served. The library is a local index, not cloud storage or a backup service.


## Niche pilot production pipeline

- A generated pilot script must be explicitly approved via `POST /api/projects/{project_id}/pilot-script/approve` before production can start.
- `POST /api/editorial/pilot-production` queues a complete local production job: AI storyboard images, Edge TTS narration, a procedural ambience track mixed under the voice using sidechain ducking and limiting, then FFmpeg slideshow rendering with SRT subtitles.
- `GET /api/projects/{project_id}/pilot-production` returns the production manifest and artifact availability. Output is saved under the per-user project folder in `pilot/`.
- The current renderer uses one generated image per visual beat, groups narration sentences in order, weights scene durations by spoken word count, and aligns SRT captions to those same scene intervals. After rendering, FFprobe verifies that the MP4 contains both video and audio streams, has the requested resolution, and stays within a small duration tolerance of the voiceover. It applies alternating slow horizontal camera pushes/pulls to add restrained motion. It does not yet perform word-level alignment, motion graphics, bespoke sound-effect generation, source fact-checking, or YouTube upload. Human review remains mandatory.

## Niche pilot script generation

- `POST /api/editorial/pilot-script` queues a generic niche-led English script draft using the configured LLM provider. It does not depend on the legacy 100-day story days.
- `GET /api/projects/{project_id}/pilot-script` retrieves the saved draft. Output includes narration, visual beats, claims, source IDs, description, hashtags, and mandatory human-review warnings.
- Claims cannot reference unknown supplied source IDs. Claims without sources are marked `needs-verification`; this is not fact-checking.

## Editorial quality gate

- `POST /api/editorial/audit` checks narration length, sentence pacing, title structure, HTTPS source records, and explicit claim-to-source ID links before production. It is a deterministic structure/traceability check only, not fact-checking, plagiarism detection, or publication approval. The UI includes a draft and source-ledger panel.

## Niche Intelligence API

- `POST /api/intelligence/niches/discover?max_results=5` runs the first-pass scan across ten broad English-language niche hypotheses. It requires the read-only YouTube connection.
- `GET /api/intelligence/niches/history?limit=10` returns saved scans.
- `GET /api/intelligence/pilot-blueprint?niche_id=ai-tools&phrase=AI%20workflow%20automation` builds a 14-day creator-side pilot plan from an exact saved sub-niche scan, without new YouTube quota.
- `GET /api/intelligence/decision-brief` builds a next-research queue from saved first-pass, deep-dive, sub-niche, and independent trend scans without making new API calls or consuming YouTube quota.
- `GET /api/intelligence/trends?months=24` returns independent monthly Wikipedia pageview attention proxies (12–60 complete months).
- `POST /api/intelligence/niches/{niche_id}/deep-dive?max_results=10` runs five distinct English query variants for one candidate, deduplicates videos, records query overlap, and extracts recurring title terms. Valid IDs are the ten candidate IDs in the first-pass response.
- `POST /api/intelligence/niches/{niche_id}/sub-niche?phrase=budget%20planner&max_results=10` tests an observed phrase with five independent query formulations; typically 500 search quota units plus enrichment. Results are saved in niche scan history.
- A deep dive makes five YouTube `search.list` requests (typically 500 quota units), plus video-stat enrichment. Run it selectively for promising candidates rather than for all ten by default.
- Deep-dive title terms are descriptive sample observations, not keyword-volume measurements. Query overlap is not proof of demand.
- The initial scan uses up to ten YouTube `search.list` requests (typically 1,000 quota units), plus video-stat enrichment. Avoid repeated scans without a reason.
- Scores are provisional discovery signals only. Search results are view-ranked and not a representative market sample. Growth, seasonality, monetization, production workload, and audience retention are not validated by this stage.

The old 100-day story generator remains in the repository temporarily for migration safety and existing test coverage, but its creation and generation flow is removed from the active desktop navigation. The new production workspace is intentionally gated until a niche has been researched and approved. Legacy story endpoints are not the current product workflow and will be removed or migrated in a later cleanup after dependent data paths are audited.


## Format-length evidence

Second-stage reports now include a descriptive length-bucket comparison (under 60 seconds, 61–180 seconds, and over 180 seconds), median views/day by bucket, and sample median/P75/P90 views/day. These are **duration proxies**, not verified Shorts-versus-long-form classifications: YouTube Shorts can be up to three minutes, and API duration alone does not establish whether a video was distributed as a Short. Unknown durations are reported separately.

Second-stage reports derive exploratory sub-niche leads from recurring single terms and adjacent two-word phrases in sampled video titles. Each lead reports video coverage, distinct channels, median views/day, and example titles. Phrase patterns can be useful for choosing more precise follow-up queries, but they are title-pattern evidence only—not keyword-volume data or proof that a sub-niche is profitable.

These figures describe the returned, search-ranked sample only. They are not platform-wide benchmarks and must not be used as predicted performance for a new channel.
## Second-stage niche deep dives

The Niche Intelligence workspace can run a five-query deep dive for an individual candidate. Results are deduplicated by video ID while preserving which query variants surfaced each video. The report includes sampled title-term frequency and public performance observations. It remains exploratory and does not replace independent trend/seasonality research, monetization validation, audience interviews, or production-cost testing.


## Evidence-gated niche decision brief

The Niche Intelligence workspace can build a decision brief from saved research. It classifies each candidate by the next useful research action: run a deep dive, test observed sub-niches, run a creator-side production pilot, or collect more evidence. Missing data is listed as a blocker rather than treated as evidence that a market is bad. The brief does not automatically select or permanently reject a niche, does not estimate revenue, and uses no new YouTube quota. A promising sub-niche still requires an original production pilot to test differentiation, workload, asset availability, and audience response.
