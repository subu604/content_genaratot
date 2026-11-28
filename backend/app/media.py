"""FFmpeg pipeline. Builds one filter graph per job so output always matches the platform's exact dimensions."""
import re, subprocess
import imageio_ffmpeg
from . import config

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


class MediaError(Exception):
    pass


def probe_duration(path) -> float:
    """ffmpeg prints 'Duration: HH:MM:SS.xx' on stderr; avoids needing ffprobe."""
    p = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)], capture_output=True, text=True, timeout=30)
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", p.stderr)
    if not m:
        if "Invalid data" in p.stderr or "No such file" in p.stderr or "Stream #0" not in p.stderr:
            raise MediaError("This file is not a readable image or video.")
        return 0.0  # still image: no duration
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def composite(w: int, h: int, fit: str, label: str) -> str:
    """fill = crop to cover the frame. fit = whole media centred over a blurred copy of itself (no cropping)."""
    if fit == "fit":
        return (f"[0:v]split[a][b];[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=25:5[bg];"
                f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[{label}]")
    return f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},setsar=1[{label}]"


def render(src, dst, input_kind: str, f: dict, fit: str, on_progress) -> None:
    """input_kind: 'image' | 'video'.  f: format rule dict.  on_progress(pct:int)."""
    w, h, out_kind = f["w"], f["h"], f["kind"]
    dur = probe_duration(src) if input_kind == "video" else 0.0
    if input_kind == "video" and dur <= 0:
        raise MediaError("Could not read the video duration.")
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-progress", "pipe:1", "-nostats"]
    total = 1.0

    if input_kind == "image" and out_kind == "image":
        cmd += ["-i", str(src), "-filter_complex", composite(w, h, fit, "v"), "-map", "[v]", "-frames:v", "1", "-q:v", "2"]
    elif input_kind == "image" and out_kind == "video":
        secs = min(config.IMAGE_VIDEO_SECONDS, f["max_s"]); total = secs
        zoom = f"[base]zoompan=z='min(zoom+0.0008,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={secs*30}:s={w}x{h}:fps=30,format=yuv420p[v]"
        cmd += ["-i", str(src), "-filter_complex", composite(w, h, fit, "base") + ";" + zoom, "-map", "[v]",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-movflags", "+faststart"]
    elif input_kind == "video" and out_kind == "video":
        total = min(dur, f["max_s"])
        cmd += ["-i", str(src), "-t", str(f["max_s"]), "-filter_complex", composite(w, h, fit, "base") + ";[base]format=yuv420p[v]",
                "-map", "[v]", "-map", "0:a?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"]
    else:  # video -> still image: grab a frame ~1s in (or the middle of very short clips)
        cmd += ["-ss", str(min(1.0, dur / 2)), "-i", str(src), "-filter_complex", composite(w, h, fit, "v"),
                "-map", "[v]", "-frames:v", "1", "-q:v", "2"]
    cmd.append(str(dst))

    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    import threading
    timer = threading.Timer(config.FFMPEG_TIMEOUT_S, proc.kill); timer.start()
    try:
        for line in proc.stdout:
            if line.startswith("out_time_us=") and total > 1:
                try:
                    on_progress(min(99, int(int(line.split("=")[1]) / 1e6 / total * 100)))
                except ValueError:
                    pass
        err = proc.stderr.read()
        proc.wait()
    finally:
        timer.cancel()
    if proc.returncode != 0:
        raise MediaError("Rendering failed: " + (err.strip().splitlines()[-1] if err.strip() else "FFmpeg timed out or was killed."))
