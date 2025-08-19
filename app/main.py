import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from html import unescape

import feedparser
import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from app.discovery import discover_and_merge


BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE_DIR / "config" / "feeds.json"
FRONTEND_DIR = BASE_DIR / "frontend"


class Cache:
    def __init__(self, ttl_seconds: int = 120):
        self.ttl = ttl_seconds
        self._data: Optional[List[Dict[str, Any]]] = None
        self._fetched_at: Optional[datetime] = None

    def get(self) -> Optional[List[Dict[str, Any]]]:
        if not self._data or not self._fetched_at:
            return None
        if (datetime.now(timezone.utc) - self._fetched_at).total_seconds() > self.ttl:
            return None
        return self._data

    def set(self, data: List[Dict[str, Any]]):
        self._data = data
        self._fetched_at = datetime.now(timezone.utc)

    def clear(self):
        self._data = None
        self._fetched_at = None


cache = Cache(ttl_seconds=120)  # Simple anti-spam cache


def load_feeds() -> List[Dict[str, str]]:
    if not CONFIG_PATH.exists():
        return []
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


IMG_TAG_RE = re.compile(r'<img[^>]+src=["\']([^"\']+)["\']', re.IGNORECASE)


def extract_image(entry: Dict[str, Any]) -> Optional[str]:
    # media:content / media:thumbnail
    media_content = entry.get("media_content") or []
    if media_content and isinstance(media_content, list):
        url = media_content[0].get("url")
        if url:
            return url

    media_thumb = entry.get("media_thumbnail") or []
    if media_thumb and isinstance(media_thumb, list):
        url = media_thumb[0].get("url")
        if url:
            return url

    # enclosure links
    for link in entry.get("links", []) or []:
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image/"):
            return link.get("href")

    # Try to parse description/content for <img>
    html_parts = []
    if "content" in entry and entry["content"]:
        for c in entry["content"]:
            if isinstance(c, dict) and c.get("value"):
                html_parts.append(c["value"])
    if entry.get("summary"):
        html_parts.append(entry.get("summary", ""))
    html = "\n".join(html_parts)
    if html:
        m = IMG_TAG_RE.search(html)
        if m:
            return m.group(1)

    return None


def norm_text(text: Optional[str]) -> str:
    if not text:
        return ""
    # Strip HTML tags in a naive way for summaries
    text = re.sub(r"<[^>]+>", " ", text)
    # Decode HTML entities (&quot;, &amp;, etc.)
    text = unescape(text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def norm_title(text: Optional[str]) -> str:
    if not text:
        return ""
    return unescape(str(text)).strip()


def to_iso(published_parsed: Any) -> Optional[str]:
    try:
        if not published_parsed:
            return None
        # feedparser returns time.struct_time sometimes
        dt = datetime(*published_parsed[:6], tzinfo=timezone.utc)
        return dt.isoformat()
    except Exception:
        return None


async def fetch_feed(client: httpx.AsyncClient, feed: Dict[str, str], per_feed_limit: int = 20) -> List[Dict[str, Any]]:
    url = feed["url"]
    name = feed.get("name") or feed.get("source") or url
    try:
        resp = await client.get(url, timeout=15)
        resp.raise_for_status()
        parsed = feedparser.parse(resp.content)
        items: List[Dict[str, Any]] = []
        for e in parsed.entries[:per_feed_limit]:
            items.append(
                {
                    "source": name,
                    "title": norm_title(e.get("title", "(sin título)")),
                    "link": e.get("link"),
                    "summary": norm_text(e.get("summary") or e.get("description")),
                    "image": extract_image(e),
                    "published": to_iso(e.get("published_parsed") or e.get("updated_parsed")),
                }
            )
        return items
    except Exception:
        return []


async def aggregate() -> List[Dict[str, Any]]:
    cached = cache.get()
    if cached is not None:
        return cached

    feeds = load_feeds()
    headers = {
        "User-Agent": "SportsRSS/1.0 (+https://localhost)",
        "Accept": "application/rss+xml, application/xml, text/xml, */*",
    }
    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        results = await asyncio.gather(*[fetch_feed(client, f) for f in feeds])

    articles: List[Dict[str, Any]] = [item for sub in results for item in sub]

    def sort_key(a: Dict[str, Any]):
        ts = a.get("published")
        try:
            return datetime.fromisoformat(ts) if ts else datetime.min.replace(tzinfo=timezone.utc)
        except Exception:
            return datetime.min.replace(tzinfo=timezone.utc)

    articles.sort(key=sort_key, reverse=True)
    cache.set(articles)
    return articles


app = FastAPI(title="Sports RSS Aggregator", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/articles")
async def get_articles():
    articles = await aggregate()
    return JSONResponse({"count": len(articles), "articles": articles})


@app.get("/api/feeds")
def get_feeds():
    return JSONResponse({"feeds": load_feeds()})


@app.post("/api/discover")
async def post_discover():
    # Ejecuta el descubrimiento y fusiona en config/feeds.json
    result = await discover_and_merge()
    # Invalida la cache de artículos para cargar nuevas fuentes en la próxima llamada
    cache.clear()
    return JSONResponse({"status": "ok", **result})


# Serve frontend
if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
