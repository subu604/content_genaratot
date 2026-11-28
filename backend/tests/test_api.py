import os, subprocess, tempfile, time
os.environ["DATA_DIR"] = tempfile.mkdtemp()
from fastapi.testclient import TestClient
from app.main import app
from app.media import FFMPEG
from app.ingest import assert_public_url, IngestError
import pytest


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def make(tmp_path, name, args):
    p = tmp_path / name
    subprocess.run([FFMPEG, "-y", "-loglevel", "error", *args, str(p)], check=True)
    return p


def wait(client, jid):
    for _ in range(120):
        j = client.get(f"/api/jobs/{jid}").json()
        if j["status"] in ("done", "failed"):
            return j
        time.sleep(0.5)
    raise AssertionError("timeout")


def test_formats(client):
    assert client.get("/api/formats").json()["instagram"]["reel"]["w"] == 1080


def test_image_to_reel_has_exact_dimensions(client, tmp_path):
    img = make(tmp_path, "t.png", ["-f", "lavfi", "-i", "testsrc=s=800x600", "-frames:v", "1"])
    r = client.post("/api/jobs", data={"platform": "instagram", "fmt": "reel"}, files={"file": ("t.png", img.read_bytes())})
    assert r.status_code == 202
    j = wait(client, r.json()["id"])
    assert j["status"] == "done" and (j["width"], j["height"]) == (1080, 1920)
    out = client.get(f"/api/jobs/{j['id']}/file")
    assert out.status_code == 200 and out.headers["content-type"].startswith("video/")


def test_video_to_youtube_short_fit(client, tmp_path):
    vid = make(tmp_path, "v.mp4", ["-f", "lavfi", "-i", "testsrc=s=640x360:d=2", "-pix_fmt", "yuv420p"])
    r = client.post("/api/jobs", data={"platform": "youtube", "fmt": "short", "fit": "fit"}, files={"file": ("v.mp4", vid.read_bytes())})
    assert wait(client, r.json()["id"])["status"] == "done"


def test_corrupt_file_fails_gracefully(client):
    r = client.post("/api/jobs", data={"platform": "tiktok", "fmt": "video"}, files={"file": ("bad.mp4", b"not a video")})
    j = wait(client, r.json()["id"])
    assert j["status"] == "failed" and j["error"]


def test_validation(client):
    assert client.post("/api/jobs", data={"platform": "x", "fmt": "y", "url": "https://a.com"}).status_code == 422
    assert client.post("/api/jobs", data={"platform": "tiktok", "fmt": "video"}, files={"file": ("a.exe", b"x")}).status_code == 415


def test_ssrf_blocked():
    for u in ("http://127.0.0.1/", "http://169.254.169.254/latest", "ftp://x.com"):
        with pytest.raises(IngestError):
            assert_public_url(u)
