"""Platform format rules: single source of truth, exposed to the UI via /api/formats."""
FORMATS = {
    "instagram": {
        "reel":   {"label": "Reel",           "ratio": "9:16", "w": 1080, "h": 1920, "kind": "video", "max_s": 90},
        "post":   {"label": "Portrait post",  "ratio": "4:5",  "w": 1080, "h": 1350, "kind": "image"},
        "square": {"label": "Square post",    "ratio": "1:1",  "w": 1080, "h": 1080, "kind": "image"},
    },
    "tiktok": {
        "video":  {"label": "TikTok video",   "ratio": "9:16", "w": 1080, "h": 1920, "kind": "video", "max_s": 60},
    },
    "youtube": {
        "short":     {"label": "Short",       "ratio": "9:16", "w": 1080, "h": 1920, "kind": "video", "max_s": 60},
        "video":     {"label": "Video",       "ratio": "16:9", "w": 1920, "h": 1080, "kind": "video", "max_s": 600},
        "thumbnail": {"label": "Thumbnail",   "ratio": "16:9", "w": 1280, "h": 720,  "kind": "image"},
    },
}
CAPTION_LIMITS = {"instagram": 2200, "tiktok": 150, "youtube": 100}  # YouTube = title length


def get_format(platform: str, fmt: str) -> dict | None:
    return FORMATS.get(platform, {}).get(fmt)
