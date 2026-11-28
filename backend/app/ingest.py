"""URL ingestion with SSRF protection: scrape Open Graph metadata + hero image of a product page."""
import ipaddress, socket
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
import httpx

UA = {"User-Agent": "Mozilla/5.0 (compatible; SocialGenBot/1.0)"}
MAX_HTML, MAX_IMG = 2 * 1024 * 1024, 15 * 1024 * 1024


class IngestError(Exception):
    pass


def assert_public_url(url: str):
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise IngestError("Only http(s) URLs are supported.")
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80))
    except socket.gaierror:
        raise IngestError("Could not resolve that hostname.")
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise IngestError("URLs pointing to private or internal addresses are blocked.")


def _get(client: httpx.Client, url: str, limit: int, want_image=False) -> tuple[bytes, str, str]:
    """GET with manual redirect handling so every hop is re-validated; size-capped streaming read."""
    for _ in range(4):
        assert_public_url(url)
        with client.stream("GET", url, headers=UA) as r:
            if r.is_redirect:
                url = urljoin(url, r.headers.get("location", ""))
                continue
            if r.status_code >= 400:
                raise IngestError(f"The page returned HTTP {r.status_code}.")
            ctype = r.headers.get("content-type", "")
            if want_image and not ctype.startswith("image/"):
                raise IngestError("The product image URL did not return an image.")
            buf = bytearray()
            for chunk in r.iter_bytes():
                buf += chunk
                if len(buf) > limit:
                    raise IngestError("Remote file is too large.")
            return bytes(buf), ctype, url
    raise IngestError("Too many redirects.")


class _Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self._t, self.title = {}, False, ""

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            k = a.get("property") or a.get("name")
            if k and a.get("content"):
                self.meta.setdefault(k.lower(), a["content"])
        elif tag == "title":
            self._t = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._t = False

    def handle_data(self, data):
        if self._t:
            self.title += data


def fetch_product(url: str, dest_stem) -> dict:
    """Returns {title, description, image_path}. Retries transient network errors once."""
    last = None
    for attempt in range(2):
        try:
            with httpx.Client(timeout=10, follow_redirects=False) as c:
                html, _, final = _get(c, url, MAX_HTML)
                m = _Meta()
                m.feed(html.decode("utf-8", "ignore"))
                img = m.meta.get("og:image") or m.meta.get("twitter:image")
                if not img:
                    raise IngestError("No product image found on that page (missing og:image). Try uploading an image instead.")
                data, ctype, _ = _get(c, urljoin(final, img), MAX_IMG, want_image=True)
            path = f"{dest_stem}.{ctype.split('/')[1].split(';')[0].replace('jpeg', 'jpg')[:4]}"
            open(path, "wb").write(data)
            return {"title": (m.meta.get("og:title") or m.title).strip(),
                    "description": (m.meta.get("og:description") or m.meta.get("description") or "").strip(),
                    "image_path": path}
        except IngestError:
            raise
        except httpx.HTTPError as e:
            last = e
    raise IngestError(f"Network error while fetching the page: {last}")
