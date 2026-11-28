"""Central configuration, all overridable through environment variables."""
import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[1] / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
OUTPUT_DIR = DATA_DIR / "outputs"
DB_PATH = DATA_DIR / "jobs.db"
FRONTEND_DIR = Path(os.getenv("FRONTEND_DIR", Path(__file__).resolve().parents[2] / "frontend" / "dist" / "socialgen" / "browser"))

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "200"))
WORKERS = int(os.getenv("WORKERS", "2"))
MAX_QUEUE = int(os.getenv("MAX_QUEUE", "20"))
JOBS_PER_MINUTE = int(os.getenv("JOBS_PER_MINUTE", "10"))   # per client IP
RETENTION_HOURS = int(os.getenv("RETENTION_HOURS", "24"))
FFMPEG_TIMEOUT_S = int(os.getenv("FFMPEG_TIMEOUT_S", "300"))
IMAGE_VIDEO_SECONDS = int(os.getenv("IMAGE_VIDEO_SECONDS", "6"))

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
CAPTION_MODEL = os.getenv("CAPTION_MODEL", "claude-sonnet-4-6")
CORS_ORIGINS = [o for o in os.getenv("CORS_ORIGINS", "http://localhost:4200").split(",") if o]

for d in (UPLOAD_DIR, OUTPUT_DIR):
    d.mkdir(parents=True, exist_ok=True)
