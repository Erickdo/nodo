"""Conector genérico RSS/Atom con GET condicional (ETag / Last-Modified)."""
import feedparser

from app.ingestion.base import Connector, ConnectorError, FetchResult, RawItem, SourceConfig
from app.ingestion.normalize import clean_title, first_image_in_html, parse_datetime, strip_html, truncate_words


class RSSConnector(Connector):
    kind = "rss"

    async def fetch(self, source: SourceConfig) -> FetchResult:
        headers = {"Accept": "application/rss+xml, application/atom+xml, application/xml;q=0.9, */*;q=0.5"}
        if source.etag:
            headers["If-None-Match"] = source.etag
        if source.last_modified:
            headers["If-Modified-Since"] = source.last_modified

        resp = await self.get(source.url, headers=headers)
        if resp.status_code == 304:
            return FetchResult(items=[], http_status=304, not_modified=True,
                               etag=source.etag, last_modified=source.last_modified)
        if resp.status_code >= 400:
            raise ConnectorError(f"HTTP {resp.status_code}", resp.status_code)

        items = parse_feed(resp.content, source)
        return FetchResult(
            items=items,
            http_status=resp.status_code,
            etag=resp.headers.get("ETag"),
            last_modified=resp.headers.get("Last-Modified"),
        )


def parse_feed(content: bytes, source: SourceConfig) -> list[RawItem]:
    parsed = feedparser.parse(content)
    if parsed.bozo and not parsed.entries:
        raise ConnectorError(f"Feed inválido: {parsed.get('bozo_exception')}")

    items: list[RawItem] = []
    for entry in parsed.entries:
        link = entry.get("link") or ""
        if not link.startswith("http"):
            continue

        # Agregadores (Google News) indican el medio original en <source>.
        publisher = source.name
        publisher_url = None
        src = entry.get("source")
        if isinstance(src, dict) and src.get("title"):
            publisher = src["title"]
            publisher_url = src.get("href")

        title = clean_title(entry.get("title", ""), publisher if publisher != source.name else None)
        if not title:
            continue

        raw_summary = entry.get("summary") or ""
        if not raw_summary and entry.get("content"):
            raw_summary = entry["content"][0].get("value", "")
        excerpt = truncate_words(strip_html(raw_summary), 400)
        # Google News repite el título como resumen: no aporta información.
        if publisher_url and excerpt.startswith(title[:40]):
            excerpt = ""

        published = None
        for key in ("published", "updated", "created"):
            if entry.get(key):
                published = parse_datetime(entry[key])
                if published:
                    break

        items.append(
            RawItem(
                url=link,
                title=title,
                publisher=publisher,
                publisher_url=publisher_url,
                excerpt=excerpt,
                published_at=published,
                author=(entry.get("author") or None),
                image_url=_extract_image(entry, raw_summary),
                language=source.language,
            )
        )
    return items


def _extract_image(entry, raw_summary: str) -> str | None:
    for key in ("media_content", "media_thumbnail"):
        media = entry.get(key) or []
        # Prioriza la imagen de mayor ancho declarada.
        candidates = [m for m in media if str(m.get("url", "")).startswith("http")
                      and (m.get("medium") in (None, "image") or key == "media_thumbnail")]
        if candidates:
            best = max(candidates, key=lambda m: int(m.get("width") or 0))
            return best["url"]
    for link in entry.get("links", []):
        if link.get("rel") == "enclosure" and str(link.get("type", "")).startswith("image") and link.get("href"):
            return link["href"]
    if entry.get("content"):
        img = first_image_in_html(entry["content"][0].get("value"))
        if img:
            return img
    return first_image_in_html(raw_summary)
