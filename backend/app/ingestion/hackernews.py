"""Hacker News vía la API oficial (Firebase). Solo historias con enlace y un mínimo de puntos.

Los puntos y comentarios se guardan como señales de interés, nunca como prueba de actualidad.
"""
import asyncio

from app.ingestion.base import Connector, FetchResult, RawItem, SourceConfig
from app.ingestion.normalize import domain_of, parse_datetime

HN_API = "https://hacker-news.firebaseio.com/v0"


class HackerNewsConnector(Connector):
    kind = "hackernews"

    async def fetch(self, source: SourceConfig) -> FetchResult:
        resp = await self.get(f"{HN_API}/topstories.json")
        ids = resp.json()[: self.settings.hn_max_items]
        sem = asyncio.Semaphore(8)

        async def load(item_id: int):
            async with sem:
                r = await self.get(f"{HN_API}/item/{item_id}.json")
                return r.json()

        results = await asyncio.gather(*(load(i) for i in ids), return_exceptions=True)
        items: list[RawItem] = []
        for data in results:
            if isinstance(data, Exception) or not data:
                continue
            if data.get("type") != "story" or not data.get("url") or data.get("dead") or data.get("deleted"):
                continue
            points = int(data.get("score") or 0)
            if points < self.settings.hn_min_points:
                continue
            domain = domain_of(data["url"])
            items.append(
                RawItem(
                    url=data["url"],
                    title=data.get("title", "").strip(),
                    publisher=domain,
                    publisher_url=f"https://{domain}",
                    published_at=parse_datetime(data.get("time")),
                    language="en",
                    signals={
                        "hn_points": points,
                        "hn_comments": int(data.get("descendants") or 0),
                        "hn_url": f"https://news.ycombinator.com/item?id={data['id']}",
                    },
                )
            )
        return FetchResult(items=items, http_status=200)
