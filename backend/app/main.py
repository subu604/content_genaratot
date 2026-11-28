import logging, re, time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from . import config, store, worker
from .formats import FORMATS, get_format

logging.basicConfig(level=logging.INFO)
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}


@asynccontextmanager
async def lifespan(_):
    worker.start()
    yield


app = FastAPI(title="SocialGen", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_methods=["GET", "POST", "DELETE"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


_hits: dict[str, deque] = defaultdict(deque)


def rate_limit(request: Request):
    ip, now = request.client.host if request.client else "?", time.time()
    q = _hits[ip]
    while q and now - q[0] > 60:
        q.popleft()
    if len(q) >= config.JOBS_PER_MINUTE:
        raise HTTPException(429, "Too many requests. Please wait a minute and try again.")
    q.append(now)


@app.get("/api/health")
def health():
    return {"status": "ok", "queue": store.queue_depth()}


@app.get("/api/formats")
def formats():
    return FORMATS


@app.post("/api/jobs", status_code=202)
async def create_job(request: Request, platform: str = Form(...), fmt: str = Form(...), fit: str = Form("fill"),
                     url: str | None = Form(None), file: UploadFile | None = File(None)):
    rate_limit(request)
    if not get_format(platform, fmt):
        raise HTTPException(422, "Unknown platform/format combination.")
    if fit not in ("fill", "fit"):
        raise HTTPException(422, "fit must be 'fill' or 'fit'.")
    if bool(url) == bool(file and file.filename):
        raise HTTPException(422, "Provide either a URL or a file, not both.")
    if store.queue_depth() >= config.MAX_QUEUE:
        raise HTTPException(503, "The server is busy. Please try again shortly.")

    if url:
        if not re.match(r"^https?://", url.strip(), re.I) or len(url) > 2000:
            raise HTTPException(422, "Enter a valid http(s) URL.")
        job = store.create(input_type="url", source=url.strip(), platform=platform, fmt=fmt, fit=fit)
    else:
        ext = Path(file.filename).suffix.lower()
        kind = "image" if ext in IMAGE_EXT else "video" if ext in VIDEO_EXT else None
        if not kind:
            raise HTTPException(415, "Unsupported file type. Use JPG/PNG/WebP or MP4/MOV/WebM.")
        job = store.create(input_type=kind, source=Path(file.filename).name[:120], platform=platform, fmt=fmt, fit=fit)
        dest, limit, size = config.UPLOAD_DIR / f"{job['id']}{ext}", config.MAX_UPLOAD_MB * 1024 * 1024, 0
        try:
            with open(dest, "wb") as out:
                while chunk := await file.read(1024 * 1024):   # stream to disk, enforce cap
                    size += len(chunk)
                    if size > limit:
                        raise HTTPException(413, f"File exceeds {config.MAX_UPLOAD_MB} MB.")
                    out.write(chunk)
        except HTTPException:
            dest.unlink(missing_ok=True); store.delete(job["id"]); raise
        store.update(job["id"], input_path=str(dest))
    worker.enqueue(job["id"])
    return store.public(store.get(job["id"]))


@app.get("/api/jobs")
def list_jobs():
    return [store.public(j) for j in store.list_recent()]


def _job_or_404(jid: str):
    j = store.get(jid)
    if not j:
        raise HTTPException(404, "Job not found.")
    return j


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    return store.public(_job_or_404(jid))


def _file(jid: str, disposition: str):
    j = _job_or_404(jid)
    if j["status"] != "done" or not j["output_path"] or not Path(j["output_path"]).exists():
        raise HTTPException(409, "Output is not ready.")
    p = Path(j["output_path"])
    return FileResponse(p, headers={"Content-Disposition": f'{disposition}; filename="{j["platform"]}-{j["fmt"]}-{jid}{p.suffix}"'})


@app.get("/api/jobs/{jid}/file")
def preview(jid: str):
    return _file(jid, "inline")


@app.get("/api/jobs/{jid}/download")
def download(jid: str):
    return _file(jid, "attachment")


@app.post("/api/jobs/{jid}/retry", status_code=202)
def retry(jid: str):
    j = _job_or_404(jid)
    if j["status"] != "failed":
        raise HTTPException(409, "Only failed jobs can be retried.")
    store.update(jid, status="queued", stage="Waiting in queue", progress=0, error=None)
    worker.enqueue(jid)
    return store.public(store.get(jid))


if config.FRONTEND_DIR.exists():   # serve the built Angular app from the same origin in production
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="web")
