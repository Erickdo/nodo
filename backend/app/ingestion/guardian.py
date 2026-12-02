"""The Guardian Open Platform (API oficial, requiere API key gratuita)."""
from app.ingestion.base import Connector, ConnectorError, FetchResult, RawItem, SourceConfig
from app.ingestion.normalize import parse_datetime, strip_html, truncate_words


class GuardianConnector(Connector):
    kind = "guardian"

    async def fetch(self, source: SourceConfig) -> FetchResult:
        key = self.settings.guardian_api_key
        if not key:
            raise ConnectorError("GUARDIAN_API_KEY no configurada")
        resp = await self.get(
            source.url,
            params={
                "section": "technology",
                "order-by": "newest",
                "page-size": 40,
                "show-fields": "trailText,thumbnail,byline",
                "api-key": key,
            },
        )
        if resp.status_code >= 400:
            raise ConnectorError(f"HTTP {resp.status_code}", resp.status_code)
        results = resp.json().get("response", {}).get("results", [])
        items = []
        for r in results:
            fields = r.get("fields", {})
            items.append(
                RawItem(
                    url=r["webUrl"],
                    title=r.get("webTitle", "").strip(),
                    publisher="The Guardian",
                    excerpt=truncate_words(strip_html(fields.get("trailText")), 400),
                    published_at=parse_datetime(r.get("webPublicationDate")),
                    author=fields.get("byline"),
                    image_url=fields.get("thumbnail"),
                    language="en",
                )
            )
        return FetchResult(items=items, http_status=resp.status_code)
