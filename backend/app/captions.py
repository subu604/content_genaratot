"""Caption/hashtag generation. Real LLM call when ANTHROPIC_API_KEY is set, deterministic template otherwise."""
import json, re
import httpx
from . import config
from .formats import CAPTION_LIMITS


def _template(title, desc, platform):
    title = title or "Check this out"
    words = [w for w in re.findall(r"[A-Za-z]{4,}", f"{title} {desc}")][:4]
    tags = [f"#{w.lower()}" for w in dict.fromkeys(words)] + ["#newdrop", f"#{platform}"]
    body = (desc or title)[: CAPTION_LIMITS[platform]]
    return {"hook": title[:80], "caption": body, "hashtags": tags[:6], "source": "template"}


def generate(title: str, desc: str, platform: str) -> dict:
    fallback = _template(title, desc, platform)
    if not config.ANTHROPIC_API_KEY or not (title or desc):
        return fallback
    prompt = (f"Write social copy for {platform}. Product: {title}. Details: {desc}\n"
              f"Reply ONLY with JSON: {{\"hook\": str, \"caption\": str (<= {CAPTION_LIMITS[platform]} chars), \"hashtags\": [5 strings starting with #]}}")
    try:
        r = httpx.post("https://api.anthropic.com/v1/messages", timeout=20,
                       headers={"x-api-key": config.ANTHROPIC_API_KEY, "anthropic-version": "2023-06-01"},
                       json={"model": config.CAPTION_MODEL, "max_tokens": 500, "messages": [{"role": "user", "content": prompt}]})
        r.raise_for_status()
        text = r.json()["content"][0]["text"]
        data = json.loads(text[text.index("{"): text.rindex("}") + 1])
        return {"hook": str(data["hook"])[:100], "caption": str(data["caption"])[: CAPTION_LIMITS[platform]],
                "hashtags": [str(h) for h in data["hashtags"]][:8], "source": "ai"}
    except Exception:  # never fail a job because the copy step failed
        return fallback
