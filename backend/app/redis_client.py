"""Cliente Redis compartido: caché, locks, pub/sub de eventos en vivo."""
import json
from typing import Any

import redis.asyncio as aioredis

from app.config import get_settings

EVENTS_CHANNEL = "nodo:events"
_redis: aioredis.Redis | None = None


def get_redis() -> aioredis.Redis:
    global _redis
    if _redis is None:
        _redis = aioredis.from_url(get_settings().redis_url, decode_responses=True)
    return _redis


async def publish_event(event_type: str, payload: dict[str, Any] | None = None) -> None:
    await get_redis().publish(EVENTS_CHANNEL, json.dumps({"type": event_type, "data": payload or {}}, default=str))


async def cache_get_json(key: str) -> Any | None:
    raw = await get_redis().get(key)
    return json.loads(raw) if raw else None


async def cache_set_json(key: str, value: Any, ttl: int) -> None:
    await get_redis().set(key, json.dumps(value, default=str), ex=ttl)


async def cache_invalidate(prefix: str = "nodo:cache:") -> None:
    r = get_redis()
    async for key in r.scan_iter(match=f"{prefix}*", count=200):
        await r.delete(key)
