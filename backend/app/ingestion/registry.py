"""Catálogo de fuentes y fábrica de conectores.

Estado verificado (diciembre 2026) — ver docs/SOURCES.md para el detalle:
- RSS públicos oficiales de cada medio: uso permitido para titulares + enlace + extracto corto.
- Hacker News: API oficial pública, sin clave.
- The Guardian: API oficial, requiere clave gratuita (GUARDIAN_API_KEY).
- Google News RSS: desactivado por defecto (ENABLE_GOOGLE_NEWS). Revisar sus términos antes de uso comercial.
  Es la vía para incluir titulares de Reuters y Bloomberg, que no ofrecen RSS público.
- Bing News Search API: retirada por Microsoft el 11/08/2025. No implementable.
- Reuters / Bloomberg directos: solo con licencia comercial (Reuters Connect / Bloomberg). No incluidos.
"""
from dataclasses import dataclass

import httpx

from app.config import Settings
from app.ingestion.base import Connector
from app.ingestion.guardian import GuardianConnector
from app.ingestion.hackernews import HackerNewsConnector
from app.ingestion.premium import GNewsConnector, NewsAPIConnector
from app.ingestion.rss import RSSConnector


@dataclass(frozen=True)
class SourceDef:
    key: str
    name: str
    kind: str
    url: str
    homepage: str
    credibility: float
    language: str = "en"
    category_hint: str | None = None
    is_official: bool = False
    is_aggregator: bool = False
    poll_seconds: int | None = None
    requires: str | None = None  # nombre del ajuste que debe estar activo


GN = "https://news.google.com/rss"
GN_PARAMS = "hl=en-US&gl=US&ceid=US:en"

SOURCES: list[SourceDef] = [
    # --- Medios tecnológicos (RSS oficiales) ---
    SourceDef("techcrunch", "TechCrunch", "rss", "https://techcrunch.com/feed/", "https://techcrunch.com", 0.85),
    SourceDef("the-verge", "The Verge", "rss", "https://www.theverge.com/rss/index.xml", "https://www.theverge.com", 0.85),
    SourceDef("wired", "Wired", "rss", "https://www.wired.com/feed/rss", "https://www.wired.com", 0.85),
    SourceDef("ars-technica", "Ars Technica", "rss", "https://feeds.arstechnica.com/arstechnica/index",
              "https://arstechnica.com", 0.88),
    SourceDef("mit-tech-review", "MIT Technology Review", "rss", "https://www.technologyreview.com/feed/",
              "https://www.technologyreview.com", 0.9),
    SourceDef("engadget", "Engadget", "rss", "https://www.engadget.com/rss.xml", "https://www.engadget.com", 0.8),
    SourceDef("9to5mac", "9to5Mac", "rss", "https://9to5mac.com/feed/", "https://9to5mac.com", 0.78, category_hint="big-tech"),
    SourceDef("android-authority", "Android Authority", "rss", "https://www.androidauthority.com/feed/",
              "https://www.androidauthority.com", 0.78, category_hint="gadgets"),
    SourceDef("bleepingcomputer", "BleepingComputer", "rss", "https://www.bleepingcomputer.com/feed/",
              "https://www.bleepingcomputer.com", 0.88, category_hint="ciberseguridad"),
    SourceDef("techradar", "TechRadar", "rss", "https://www.techradar.com/rss", "https://www.techradar.com", 0.75),
    SourceDef("cnbc-tech", "CNBC Technology", "rss", "https://www.cnbc.com/id/19854910/device/rss/rss.html",
              "https://www.cnbc.com/technology/", 0.88),
    SourceDef("xataka", "Xataka", "rss", "https://www.xataka.com/feedburner.xml", "https://www.xataka.com", 0.78,
              language="es"),
    # --- Comunidad ---
    SourceDef("hackernews", "Hacker News", "hackernews", "https://hacker-news.firebaseio.com/v0",
              "https://news.ycombinator.com", 0.65, is_aggregator=True, poll_seconds=900),
    # --- Fuentes oficiales ---
    SourceDef("openai-news", "OpenAI News", "rss", "https://openai.com/news/rss.xml", "https://openai.com/news",
              0.9, category_hint="inteligencia-artificial", is_official=True, poll_seconds=1800),
    SourceDef("google-blog", "Google Blog", "rss", "https://blog.google/rss/", "https://blog.google", 0.9,
              category_hint="big-tech", is_official=True, poll_seconds=1800),
    SourceDef("nasa", "NASA", "rss", "https://www.nasa.gov/news-release/feed/", "https://www.nasa.gov", 0.95,
              category_hint="espacio-ciencia", is_official=True, poll_seconds=1800),
    SourceDef("cisa", "CISA Advisories", "rss", "https://www.cisa.gov/cybersecurity-advisories/all.xml",
              "https://www.cisa.gov", 0.95, category_hint="ciberseguridad", is_official=True, poll_seconds=1800),
    # --- API con clave ---
    SourceDef("guardian-tech", "The Guardian Technology", "guardian", "https://content.guardianapis.com/search",
              "https://www.theguardian.com/technology", 0.88, requires="guardian_api_key"),
    # --- Premium (se activan con su API key) ---
    SourceDef("newsapi-tech", "NewsAPI · Technology", "newsapi", "https://newsapi.org/v2/top-headlines",
              "https://newsapi.org", 0.7, is_aggregator=True, poll_seconds=1800, requires="newsapi_key"),
    SourceDef("gnews-io-tech", "GNews · Technology", "gnews", "https://gnews.io/api/v4/top-headlines",
              "https://gnews.io", 0.7, is_aggregator=True, poll_seconds=1800, requires="gnews_api_key"),
    # --- Google News (opcional; incluye Reuters y Bloomberg vía búsqueda por sitio) ---
    SourceDef("gnews-technology", "Google News · Technology", "rss",
              f"{GN}/headlines/section/topic/TECHNOLOGY?{GN_PARAMS}", "https://news.google.com", 0.7,
              is_aggregator=True, requires="enable_google_news"),
    SourceDef("gnews-reuters-tech", "Reuters Technology (vía Google News)", "rss",
              f"{GN}/search?q=when:1d+site:reuters.com/technology&{GN_PARAMS}", "https://www.reuters.com/technology/",
              0.95, is_aggregator=True, requires="enable_google_news"),
    SourceDef("gnews-bloomberg-tech", "Bloomberg Technology (vía Google News)", "rss",
              f"{GN}/search?q=when:1d+site:bloomberg.com/news+technology&{GN_PARAMS}",
              "https://www.bloomberg.com/technology", 0.95, is_aggregator=True, requires="enable_google_news"),
]

# Credibilidad por dominio editor (se usa para artículos que llegan vía agregadores).
PUBLISHER_CREDIBILITY: dict[str, float] = {
    "reuters.com": 0.95, "bloomberg.com": 0.95, "apnews.com": 0.95, "ft.com": 0.93, "wsj.com": 0.93,
    "nytimes.com": 0.92, "theguardian.com": 0.9, "bbc.com": 0.92, "bbc.co.uk": 0.92, "cnbc.com": 0.88,
    "technologyreview.com": 0.9, "arstechnica.com": 0.88, "bleepingcomputer.com": 0.88, "theverge.com": 0.85,
    "techcrunch.com": 0.85, "wired.com": 0.85, "engadget.com": 0.8, "9to5mac.com": 0.78,
    "androidauthority.com": 0.78, "techradar.com": 0.75, "zdnet.com": 0.8, "axios.com": 0.88,
    "theinformation.com": 0.9, "github.com": 0.7, "arxiv.org": 0.75, "nature.com": 0.95, "science.org": 0.95,
    "xataka.com": 0.78, "openai.com": 0.9, "anthropic.com": 0.9, "blog.google": 0.9, "nasa.gov": 0.95,
    "cisa.gov": 0.95, "microsoft.com": 0.9, "apple.com": 0.9, "nvidia.com": 0.9,
}
DEFAULT_PUBLISHER_CREDIBILITY = 0.6


def publisher_credibility(domain: str, fallback: float = DEFAULT_PUBLISHER_CREDIBILITY) -> float:
    domain = domain.lower()
    while domain:
        if domain in PUBLISHER_CREDIBILITY:
            return PUBLISHER_CREDIBILITY[domain]
        if "." not in domain:
            break
        domain = domain.split(".", 1)[1]
    return fallback


def source_is_available(sdef: SourceDef, settings: Settings) -> tuple[bool, str | None]:
    if sdef.requires is None:
        return True, None
    value = getattr(settings, sdef.requires, None)
    if value:
        return True, None
    return False, f"Requiere configurar {sdef.requires.upper()}"


CONNECTORS: dict[str, type[Connector]] = {
    "rss": RSSConnector,
    "hackernews": HackerNewsConnector,
    "guardian": GuardianConnector,
    "newsapi": NewsAPIConnector,
    "gnews": GNewsConnector,
}


def build_connector(kind: str, client: httpx.AsyncClient) -> Connector:
    return CONNECTORS[kind](client)
