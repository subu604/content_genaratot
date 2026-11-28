"""Async job pipeline: bounded in-process queue + worker threads. Swap for Celery/RQ + object storage to scale out."""
import logging, os, queue, threading, time
from pathlib import Path
from . import captions, config, ingest, media, store
from .formats import get_format

log = logging.getLogger("worker")
_q: "queue.Queue[str]" = queue.Queue()
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}


def enqueue(jid: str):
    _q.put(jid)


def _process(jid: str):
    job = store.get(jid)
    f = get_format(job["platform"], job["fmt"])
    store.update(jid, status="processing", progress=3, stage="Starting", attempts=job["attempts"] + 1)
    title = desc = ""
    src, in_kind = job["input_path"], None

    if job["input_type"] == "url":
        store.update(jid, stage="Reading product page", progress=8)
        prod = ingest.fetch_product(job["source"], config.UPLOAD_DIR / jid)
        src, title, desc, in_kind = prod["image_path"], prod["title"], prod["description"], "image"
        store.update(jid, input_path=src)
    else:
        in_kind = "image" if job["input_type"] == "image" else "video"
        title = Path(job["source"]).stem.replace("_", " ").replace("-", " ")

    store.update(jid, stage="Rendering " + f["kind"], progress=15)
    ext = ".mp4" if f["kind"] == "video" else ".jpg"
    out = config.OUTPUT_DIR / f"{jid}{ext}"
    media.render(src, out, in_kind, f, job["fit"], lambda p: store.update(jid, progress=15 + int(p * 0.75)))

    store.update(jid, stage="Writing caption", progress=93)
    cap = captions.generate(title, desc, job["platform"])
    store.update(jid, status="done", stage="Ready", progress=100, output_path=str(out), output_kind=f["kind"],
                 width=f["w"], height=f["h"], caption=cap)


def _loop():
    while True:
        jid = _q.get()
        try:
            _process(jid)
        except (ingest.IngestError, media.MediaError) as e:   # expected, user-actionable failures
            store.update(jid, status="failed", stage="Failed", error=str(e))
        except Exception:                                       # unexpected: log detail, show generic message
            log.exception("job %s crashed", jid)
            store.update(jid, status="failed", stage="Failed", error="Something went wrong while generating. Please try again.")
        finally:
            _q.task_done()


def _janitor():
    """Deletes expired jobs + files so disk doesn't grow unbounded."""
    while True:
        time.sleep(600)
        for j in store.expired(time.time() - config.RETENTION_HOURS * 3600):
            for p in (j.get("input_path"), j.get("output_path")):
                if p and os.path.exists(p):
                    os.remove(p)
            store.delete(j["id"])


def start():
    for _ in range(config.WORKERS):
        threading.Thread(target=_loop, daemon=True).start()
    threading.Thread(target=_janitor, daemon=True).start()
    for jid in store.pending_ids():
        enqueue(jid)
