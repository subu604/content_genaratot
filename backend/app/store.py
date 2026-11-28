"""SQLite persistence for jobs (stdlib only). Survives restarts; queued jobs are re-enqueued on boot."""
import json, sqlite3, threading, time, uuid
from .config import DB_PATH

_lock = threading.Lock()
_conn = sqlite3.connect(DB_PATH, check_same_thread=False)
_conn.row_factory = sqlite3.Row
_conn.execute("""CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, status TEXT, stage TEXT, progress INTEGER DEFAULT 0,
    input_type TEXT, source TEXT, platform TEXT, fmt TEXT, fit TEXT,
    input_path TEXT, output_path TEXT, output_kind TEXT, width INTEGER, height INTEGER,
    caption TEXT, error TEXT, attempts INTEGER DEFAULT 0, created_at REAL, updated_at REAL)""")
_conn.commit()

PUBLIC = ("id status stage progress input_type source platform fmt fit output_kind width height caption error created_at updated_at").split()


def _row(r):
    if not r:
        return None
    d = dict(r)
    d["caption"] = json.loads(d["caption"]) if d["caption"] else None
    return d


def public(d):
    return {k: d[k] for k in PUBLIC} if d else None


def create(**f) -> dict:
    jid, now = uuid.uuid4().hex[:12], time.time()
    with _lock:
        _conn.execute("INSERT INTO jobs (id,status,stage,progress,input_type,source,platform,fmt,fit,input_path,created_at,updated_at)"
                      " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                      (jid, "queued", "Waiting in queue", 0, f["input_type"], f["source"], f["platform"], f["fmt"], f["fit"], f.get("input_path"), now, now))
        _conn.commit()
    return get(jid)


def get(jid: str):
    with _lock:
        return _row(_conn.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone())


def update(jid: str, **f):
    if "caption" in f:
        f["caption"] = json.dumps(f["caption"])
    f["updated_at"] = time.time()
    cols = ",".join(f"{k}=?" for k in f)
    with _lock:
        _conn.execute(f"UPDATE jobs SET {cols} WHERE id=?", (*f.values(), jid))
        _conn.commit()


def list_recent(limit=20):
    with _lock:
        return [_row(r) for r in _conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,))]


def pending_ids():
    """Jobs interrupted by a restart go back to the queue."""
    with _lock:
        _conn.execute("UPDATE jobs SET status='queued', stage='Re-queued after restart', progress=0 WHERE status='processing'")
        _conn.commit()
        return [r["id"] for r in _conn.execute("SELECT id FROM jobs WHERE status='queued' ORDER BY created_at")]


def queue_depth() -> int:
    with _lock:
        return _conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','processing')").fetchone()[0]


def expired(cutoff: float):
    with _lock:
        return [_row(r) for r in _conn.execute("SELECT * FROM jobs WHERE created_at<?", (cutoff,))]


def delete(jid: str):
    with _lock:
        _conn.execute("DELETE FROM jobs WHERE id=?", (jid,))
        _conn.commit()
