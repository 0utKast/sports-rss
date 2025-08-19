import asyncio
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

import feedparser
import httpx

BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = BASE_DIR / "config" / "feeds.json"


@dataclass
class Seed:
    name: str
    base: str
    category: str
    language: str
    country: Optional[str] = None


SEEDS: List[Seed] = [
    # General (ES / LatAm)
    Seed("AS (ES)", "https://as.com", "general", "es", "ES"),
    Seed("Sport (ES)", "https://www.sport.es/es", "general", "es", "ES"),
    Seed("El Desmarque (ES)", "https://eldesmarque.com", "general", "es", "ES"),
    Seed("Relevo (ES)", "https://www.relevo.com", "general", "es", "ES"),
    Seed("20minutos Deportes (ES)", "https://www.20minutos.es/deportes/", "general", "es", "ES"),
    Seed("ABC Deportes (ES)", "https://www.abc.es/deportes/", "general", "es", "ES"),
    Seed("El País Deportes (ES)", "https://elpais.com/deportes/", "general", "es", "ES"),
    Seed("El Mundo Deportes (ES)", "https://www.elmundo.es/deportes/", "general", "es", "ES"),
    Seed("La Vanguardia Deportes (ES)", "https://www.lavanguardia.com/deportes", "general", "es", "ES"),
    Seed("El Periódico Deportes (ES)", "https://www.elperiodico.com/es/deportes/", "general", "es", "ES"),
    Seed("TyC Sports (AR)", "https://www.tycsports.com", "general", "es", "AR"),
    Seed("Olé (AR)", "https://www.ole.com.ar", "general", "es", "AR"),
    Seed("Récord (MX)", "https://www.record.com.mx", "general", "es", "MX"),
    Seed("Mediotiempo (MX)", "https://www.mediotiempo.com", "general", "es", "MX"),
    Seed("Depor (PE)", "https://depor.com", "general", "es", "PE"),
    Seed("El Comercio Deportes (PE)", "https://elcomercio.pe/deporte-total/", "general", "es", "PE"),
    Seed("El Tiempo Deportes (CO)", "https://www.eltiempo.com/deportes", "general", "es", "CO"),

    # Fútbol
    Seed("Goal (ES)", "https://www.goal.com/es", "football", "es"),
    Seed("Fichajes.com (ES)", "https://www.fichajes.com", "football", "es"),
    Seed("Mundo Deportivo Fútbol (ES)", "https://www.mundodeportivo.com/futbol", "football", "es", "ES"),
    Seed("Marca Fútbol (ES)", "https://www.marca.com/futbol.html", "football", "es", "ES"),

    # Motorsport
    Seed("Motorsport.com (ES)", "https://es.motorsport.com", "motorsport", "es"),
    Seed("SoyMotor (ES)", "https://soymotor.com", "motorsport", "es"),
    Seed("Motorpasión Moto (ES)", "https://www.motorpasionmoto.com", "motorsport", "es"),
    Seed("MotoGP (ES)", "https://www.motogp.com/es/news/", "motorsport", "es"),
    Seed("Autosport (EN)", "https://www.autosport.com", "motorsport", "en", "UK"),
    Seed("The Race (EN)", "https://the-race.com", "motorsport", "en"),

    # NBA / Basket
    Seed("nbamaniacs (ES)", "https://www.nbamaniacs.com", "nba", "es", "ES"),
    Seed("Gigantes (ES)", "https://www.gigantes.com", "nba", "es", "ES"),
    Seed("SoloBasket (ES)", "https://www.solobasket.com", "nba", "es", "ES"),
    Seed("Kia en Zona (ES)", "https://kiaenzona.com", "nba", "es", "ES"),
    Seed("ESPN NBA (EN)", "https://www.espn.com/nba/", "nba", "en", "US"),

    # Global general (EN)
    Seed("BBC Sport (EN)", "https://www.bbc.co.uk/sport", "general", "en", "UK"),
    Seed("The Guardian Sport (EN)", "https://www.theguardian.com/sport", "general", "en", "UK"),
    Seed("Sky Sports (EN)", "https://www.skysports.com", "general", "en", "UK"),
]


FEED_CANDIDATES = [
    "/feed/",
    "/feed",
    "/rss",
    "/rss.xml",
    "/atom.xml",
    "/rss/all/news/",
    "/es/news/rss",
    "/nba/rss",
    "/rss/nba/news",
]


ALT_LINK_RE = re.compile(
    r"<link[^>]+rel=[\"']alternate[\"'][^>]+type=[\"'](application/(?:rss|atom)\+xml)[\"'][^>]+href=[\"']([^\"']+)[\"']",
    re.IGNORECASE,
)


def ensure_http(url: str) -> str:
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return "https://" + url.lstrip("/")


async def try_feed(client: httpx.AsyncClient, url: str) -> Optional[str]:
    try:
        r = await client.get(url, timeout=15)
        if r.status_code >= 400:
            return None
        parsed = feedparser.parse(r.content)
        if parsed.entries:
            return str(r.url)
    except Exception:
        return None
    return None


async def discover_for_seed(client: httpx.AsyncClient, seed: Seed) -> Optional[Dict[str, Any]]:
    base = ensure_http(seed.base)

    for suffix in FEED_CANDIDATES:
        test_url = base.rstrip("/") + suffix
        ok = await try_feed(client, test_url)
        if ok:
            return {
                "name": seed.name,
                "url": ok,
                "category": seed.category,
                "language": seed.language,
                "country": seed.country,
            }

    try:
        resp = await client.get(base, timeout=15)
        html = resp.text
        candidates = []
        for m in ALT_LINK_RE.finditer(html):
            href = m.group(2)
            if href.startswith("/"):
                href = str(httpx.URL(base).join(href))
            candidates.append(href)
        seen: Set[str] = set()
        for u in candidates:
            if u in seen:
                continue
            seen.add(u)
            ok = await try_feed(client, u)
            if ok:
                return {
                    "name": seed.name,
                    "url": ok,
                    "category": seed.category,
                    "language": seed.language,
                    "country": seed.country,
                }
    except Exception:
        pass

    try:
        url = httpx.URL(base)
        root = f"{url.scheme}://{url.host}"
        if root != base:
            for suffix in FEED_CANDIDATES:
                test_url = root + suffix
                ok = await try_feed(client, test_url)
                if ok:
                    return {
                        "name": seed.name,
                        "url": ok,
                        "category": seed.category,
                        "language": seed.language,
                        "country": seed.country,
                    }
    except Exception:
        pass

    return None


async def discover_and_merge() -> Dict[str, Any]:
    headers = {
        "User-Agent": "SportsRSS-Discover/1.0 (+https://localhost)",
        "Accept": "text/html,application/xml,application/rss+xml,application/atom+xml,*/*",
    }
    async with httpx.AsyncClient(headers=headers, follow_redirects=True) as client:
        tasks = [discover_for_seed(client, s) for s in SEEDS]
        found = [r for r in await asyncio.gather(*tasks) if r]

    existing: List[Dict[str, Any]] = []
    if CONFIG_PATH.exists():
        existing = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))

    urls: Set[str] = {f.get("url") for f in existing}
    merged: List[Dict[str, Any]] = existing[:]

    added = 0
    for item in found:
        if item["url"] not in urls:
            merged.append({k: v for k, v in item.items() if v is not None})
            urls.add(item["url"])
            added += 1

    merged.sort(key=lambda x: (x.get("language", ""), x.get("category", ""), x.get("name", "")))
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")

    return {"seeds": len(SEEDS), "found": len(found), "added": added, "total": len(merged)}

