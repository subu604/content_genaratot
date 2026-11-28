# Implementation notes

## What this is built on
A job-based media pipeline. The browser submits an input + platform + format; the API stores a job and returns immediately; a worker pool turns the input into a correctly sized asset with FFmpeg, then writes platform-specific copy. The UI tracks the job and previews/downloads the result.

## Real vs. simulated
| Area | Status |
|---|---|
| URL, image and video input | **Real**, all three work end to end |
| Resizing/cropping/blur-fit to exact platform dimensions, trimming, MP4 (H.264/AAC) and JPG encoding | **Real** (FFmpeg) |
| Image→video motion (slow zoom) | **Real**, deterministic effect, not generative AI |
| Async queue, progress, persistence, retry, cleanup | **Real** (in-process threads + SQLite) |
| Captions/hashtags | **Real with `ANTHROPIC_API_KEY`**; otherwise **simulated** with a template from page title/description |
| Generative video/image models (text-to-video, background replacement, voiceover) | **Not included.** Generation is deterministic media transformation, which keeps it reliable and free to run |
| Publishing to platforms | Not included |

## Key decisions
- **FastAPI + Angular**: typed API, async-friendly, a standalone-component SPA served by the same container (one deploy artifact, no CORS in prod).
- **FFmpeg over AI generation**: the brief stresses format rules, async handling and failure modes. A deterministic pipeline guarantees exact output dimensions; AI is used where it adds value without risking correctness (copy).
- **SQLite + threads instead of Redis/Celery**: zero infrastructure for a reviewer to run. The `store`/`worker` boundary is narrow so swapping in Postgres + a real queue is localised.
- **Polling over WebSockets/SSE**: simpler, proxy-friendly, adequate at 1 req/s per active job.
- **Format rules in one table** consumed by both API validation and UI.
- Caption failures never fail a job (fall back to template).

## Known issues / trade-offs
- Single-node: local disk and in-process queue; horizontal scaling needs object storage + external queue.
- No user accounts: job IDs are unguessable but the history list is global per instance. Fine for a demo, must be per-user before real use.
- URL ingestion relies on `og:image`; JS-rendered or bot-protected pages may fail (error explains, user can upload instead). DNS-rebinding between validation and fetch is a residual SSRF risk; production should pin the resolved IP or use an egress proxy.
- Video-to-video re-encodes at `veryfast`; large 4K inputs are slow on small instances.
- No text overlays or music yet; rate limit is in-memory per process.

## Next highest-value improvements
1. Auth + per-user history; Postgres; S3/R2 storage with signed URLs; Redis-backed queue (RQ/Celery) with autoscaled workers.
2. Brand kit templates: text overlay, logo, price badge, captions burned in, safe-zone guides per platform.
3. Multi-image carousels and slideshows from a product page; background music; AI voiceover; auto-subtitles (Whisper).
4. Generative variants via image/video models behind the same job interface, with A/B variant generation.
5. Direct publish/scheduling via platform APIs, usage metering and observability (structured logs, metrics, Sentry).
