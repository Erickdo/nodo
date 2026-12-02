"""Contrato común de los conectores. Cada proveedor es independiente: si uno falla, los demás siguen."""
import asyncio
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime

import httpx

from app.config import get_settings


@dataclass
class RawItem:
    url: str
    title: str
    publisher: str
    excerpt: str = ""
    published_at: datetime | None = None
    author: str | None = None
    image_url: str | None = None
    language: str | None = None
    publisher_url: str | None = None  # para agregadores (Google News, Hacker News)
    signals: dict = field(default_factory=dict)


@dataclass
class FetchResult:
    items: list[RawItem]
    http_status: int | None = None
    not_modified: bool = False
    etag: str | None = None
    last_modified: str | None = None


class ConnectorError(Exception):
    def __init__(self, message: str, http_status: int | None = None, retry_after: float | None = None):
        super().__init__(message)
        self.http_status = http_status
        self.retry_after = retry_after


@dataclass
class SourceConfig:
    key: str
    name: str
    url: str
    language: str = "en"
    etag: str | None = None
    last_modified: str | None = None


class Connector(ABC):
    kind: str = "base"

    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.settings = get_settings()

    @abstractmethod
    async def fetch(self, source: SourceConfig) -> FetchResult: ...

    async def get(self, url: str, headers: dict | None = None, params: dict | None = None) -> httpx.Response:
        """GET con reintentos exponenciales para errores de red, 5xx y 429 (respetando Retry-After)."""
        attempts = self.settings.http_max_retries + 1
        last_exc: Exception | None = None
        for attempt in range(attempts):
            try:
                resp = await self.client.get(url, headers=headers, params=params)
            except (httpx.TransportError, httpx.TimeoutException) as exc:
                last_exc = exc
                if attempt < attempts - 1:
                    await asyncio.sleep(2 ** attempt)
                    continue
                raise ConnectorError(f"Error de red: {exc.__class__.__name__}: {exc}") from exc

            if resp.status_code == 429 or resp.status_code >= 500:
                retry_after = _retry_after(resp)
                if attempt < attempts - 1 and (retry_after is None or retry_after <= 30):
                    await asyncio.sleep(retry_after or 2 ** attempt)
                    continue
                raise ConnectorError(f"HTTP {resp.status_code}", resp.status_code, retry_after)
            return resp
        raise ConnectorError(f"Fallo tras reintentos: {last_exc}")


def _retry_after(resp: httpx.Response) -> float | None:
    value = resp.headers.get("Retry-After")
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None
