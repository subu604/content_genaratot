# SocialGen: AI-assisted social content generator

Turn a **product URL, image or video** into a **platform-ready image or video** (Instagram, TikTok, YouTube) at the exact required dimensions, with status tracking, preview, download and generated caption/hashtags.

**Stack:** Angular 19 (standalone components + signals) · Python 3.12 / FastAPI · SQLite · FFmpeg (bundled via `imageio-ffmpeg`) · optional Claude API for captions.

## Quick start (local)

Requirements: **Python 3.10+**, **Node.js 20+** and npm. No system FFmpeg needed.

**Mac / Linux** (in a terminal):
```bash
unzip socialgen.zip && cd socialgen
./start.sh
```
**Windows:** extract the zip, double-click **`start.bat`** (or run it from Command Prompt: `start.bat`). The window stays open; wait for the line "Starting server".

Then open http://localhost:8000
`start.sh` creates a venv, installs Python deps, builds the Angular app, and serves UI + API from one process.

### Optional: AI-written captions
```bash
export ANTHROPIC_API_KEY=sk-ant-...   # without it, a template caption is used
```

### Docker
```bash
docker compose up --build            # http://localhost:8000
```

### Development mode (hot reload)
```bash
cd backend && python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# second terminal
cd frontend && npm install && npx ng serve --proxy-config proxy.conf.json   # http://localhost:4200
```

### Tests
```bash
cd backend && . .venv/bin/activate && pytest -q
```
Tests render real media with FFmpeg and assert exact output dimensions, graceful failure on corrupt files, validation and SSRF blocking.

### Deploy
The Dockerfile works as-is on Render, Railway, Fly.io or any container host (set `PORT`; mount a volume at `/data` for persistence). Needs ~1 GB RAM for 1080p video.

## Format rules
| Platform | Format | Size | Output |
|---|---|---|---|
| Instagram | Reel | 1080×1920 (9:16) | MP4, max 90s |
| Instagram | Portrait post / Square post | 1080×1350 / 1080×1080 | JPG |
| TikTok | Video | 1080×1920 | MP4, max 60s |
| YouTube | Short / Video / Thumbnail | 1080×1920 / 1920×1080 / 1280×720 | MP4 (max 60s / 10min) / JPG |

Defined once in `backend/app/formats.py`; the UI reads them from `GET /api/formats`, so adding a format is a one-line change.

Framing: **Fill and crop** (cover) or **Fit with blurred edges** (nothing cropped; media is centred over a blurred copy of itself).

Input → output matrix (all real): image→image, image→video (6s slow-zoom), video→video (re-framed, audio kept, trimmed to platform max), video→image (frame grab), URL→(image|video) via the product's hero image.

## Architecture
```
Angular UI ──HTTP──▶ FastAPI ──▶ SQLite (jobs)
   ▲  polls GET /api/jobs/{id}      │
   │                                ▼
   └──── preview/download ◀── worker threads ──▶ ingest.py (URL scrape, SSRF-guarded)
                                                 media.py  (FFmpeg filter graph)
                                                 captions.py (Claude or template)
```
- `POST /api/jobs` validates, stores the job, returns **202** and a job id; the worker pool processes asynchronously.
- UI polls every second, shows stage and progress (FFmpeg `-progress` output), tolerates transient network errors.
- Job states: `queued → processing → done | failed`. Failed jobs show an actionable message and a **Try again** button.
- Jobs and files persist; on restart, interrupted jobs are re-queued. A janitor deletes jobs/files after 24h.

### Endpoints
`GET /api/formats` · `POST /api/jobs` (multipart: `platform`, `fmt`, `fit`, `url` *or* `file`) · `GET /api/jobs` · `GET /api/jobs/{id}` · `GET /api/jobs/{id}/file` (preview) · `GET /api/jobs/{id}/download` · `POST /api/jobs/{id}/retry` · `GET /api/health`

## Security & robustness
- **SSRF protection**: only public http(s) addresses; every redirect hop re-resolved and validated; size caps on HTML (2 MB) and images (15 MB).
- Upload extension allow-list, streamed size cap (200 MB), files saved under generated IDs (never user-supplied names), FFmpeg validates real content.
- Per-IP rate limit, queue-depth cap (503 when busy), FFmpeg timeout, security headers, non-root container.
- Unexpected errors are logged server-side; users see a generic message.

## Configuration (env vars)
`PORT`, `DATA_DIR`, `WORKERS` (2), `MAX_UPLOAD_MB` (200), `MAX_QUEUE` (20), `JOBS_PER_MINUTE` (10), `RETENTION_HOURS` (24), `FFMPEG_TIMEOUT_S` (300), `IMAGE_VIDEO_SECONDS` (6), `ANTHROPIC_API_KEY`, `CAPTION_MODEL`, `CORS_ORIGINS`.

## Assumptions & limitations
See `IMPLEMENTATION_NOTES.md` for real vs. simulated, trade-offs and roadmap.
