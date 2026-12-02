"""Conectores para proveedores premium/de pago. Se activan solo si existe su API key.

- NewsAPI.org: el plan gratuito (Developer) NO permite uso en producción; requiere plan de pago.
- GNews.io: plan gratuito limitado (100 req/día); planes de pago para producción.
Ambos devuelven titulares + descripción + URL original, igual que un RSS.
"""
from app.ingestion.base import Connector, ConnectorError, FetchResult, RawItem, SourceConfig
from app.ingestion.normalize import domain_of, parse_datetime, strip_html, truncate_words


class NewsAPIConnector(Connector):
    kind = "newsapi"

    async def fetch(self, source: SourceConfig) -> FetchResult:
        key = self.settings.newsapi_key
        if not key:
            raise ConnectorError("NEWSAPI_KEY no configurada")
        resp = await self.get(source.url, params={"category": "technology", "language": "en", "pageSize": 50},
                              headers={"X-Api-Key": key})
        if resp.status_code >= 400:
            raise ConnectorError(f"HTTP {resp.status_code}", resp.status_code)
        items = []
        for a in resp.json().get("articles", []):
            url = a.get("url") or ""
            if not url.startswith("http") or a.get("title") in (None, "[Removed]"):
                continue
            publisher = (a.get("source") or {}).get("name") or domain_of(url)
            title = (a.get("title") or "").removesuffix(f" - {publisher}").strip()
            items.append(RawItem(
                url=url, title=title, publisher=publisher, publisher_url=f"https://{domain_of(url)}",
                excerpt=truncate_words(strip_html(a.get("description")), 400),
                published_at=parse_datetime(a.get("publishedAt")), author=a.get("author"),
                image_url=a.get("urlToImage"), language="en",
            ))
        return FetchResult(items=items, http_status=resp.status_code)


class GNewsConnector(Connector):
    kind = "gnews"

    async def fetch(self, source: SourceConfig) -> FetchResult:
        key = self.settings.gnews_api_key
        if not key:
            raise ConnectorError("GNEWS_API_KEY no configurada")
        resp = await self.get(source.url, params={"category": "technology", "lang": "en", "max": 50, "apikey": key})
        if resp.status_code >= 400:
            raise ConnectorError(f"HTTP {resp.status_code}", resp.status_code)
        items = []
        for a in resp.json().get("articles", []):
            url = a.get("url") or ""
            if not url.startswith("http"):
                continue
            src = a.get("source") or {}
            items.append(RawItem(
                url=url, title=(a.get("title") or "").strip(), publisher=src.get("name") or domain_of(url),
                publisher_url=src.get("url"), excerpt=truncate_words(strip_html(a.get("description")), 400),
                published_at=parse_datetime(a.get("publishedAt")), image_url=a.get("image"), language="en",
            ))
        return FetchResult(items=items, http_status=resp.status_code)
