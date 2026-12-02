"""Worker de recopilación y procesamiento.

Bucle cada SCHEDULER_TICK_SECONDS:
 1. Toma el liderazgo con un lock en Redis (permite varias réplicas sin trabajo duplicado).
 2. Consulta en paralelo las fuentes cuyo próximo turno venció (con límite de concurrencia).
    Cada fuente tiene su propio intervalo, backoff exponencial y circuito de errores.
 3. Agrupa artículos nuevos en historias, ejecuta la IA (TOP primero), recalcula el radar
    y la puntuación TOP, e informa de los cambios al frontend vía Redis pub/sub → SSE.

Ejecutar:  python -m app.worker.main
"""
import asyncio
import json
import signal
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import or_, select

from app.config import get_settings
from app.db import SessionLocal
from app.log import get_logger, setup_logging
from app.models import Source, Story
from app.processing.ai import build_provider
from app.redis_client import cache_invalidate, get_redis, publish_event
from app.services import pipeline

log = get_logger("worker")
LOCK_KEY = "nodo:worker:leader"
REFRESH_KEY = "nodo:worker:refresh_requested"
STATUS_KEY = "nodo:status"
RADAR_KEY = "nodo:radar"
TOP10_KEY = "nodo:top10"
RESCORE_EVERY = timedelta(minutes=5)


class Worker:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.stop = asyncio.Event()
        self.last_rescore = datetime.min.replace(tzinfo=timezone.utc)
        self.worker_id = f"w-{id(self):x}"

    async def run(self) -> None:
        async with SessionLocal() as session:
            await pipeline.sync_sources(session)
        limits = httpx.Limits(max_connections=20, max_keepalive_connections=10)
        async with httpx.AsyncClient(
            timeout=self.settings.http_timeout_seconds, follow_redirects=True, limits=limits,
            headers={"User-Agent": self.settings.user_agent},
        ) as http, httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds) as ai_http:
            self.http, self.provider = http, build_provider(ai_http)
            async with SessionLocal() as session:
                queued = await pipeline.enable_pending_processing(session, self.provider)
            log.info("worker_started", ai=self.settings.ai_mode, queued=queued,
                     tick=self.settings.scheduler_tick_seconds)
            while not self.stop.is_set():
                try:
                    if await self._acquire_leadership():
                        await self.cycle()
                except Exception:  # noqa: BLE001
                    log.exception("cycle_failed")
                try:
                    await asyncio.wait_for(self._wait_tick(), timeout=self.settings.scheduler_tick_seconds)
                except asyncio.TimeoutError:
                    pass

    async def _wait_tick(self) -> None:
        """Termina antes si llega una petición manual de actualización o la señal de parada."""
        r = get_redis()
        while not self.stop.is_set():
            if await r.exists(REFRESH_KEY):
                return
            await asyncio.sleep(1)

    async def _acquire_leadership(self) -> bool:
        r = get_redis()
        ttl = self.settings.scheduler_tick_seconds * 4
        if await r.set(LOCK_KEY, self.worker_id, nx=True, ex=ttl):
            return True
        if await r.get(LOCK_KEY) == self.worker_id:
            await r.expire(LOCK_KEY, ttl)
            return True
        return False

    async def cycle(self) -> None:
        r = get_redis()
        forced = bool(await r.delete(REFRESH_KEY))
        now = datetime.now(timezone.utc)
        async with SessionLocal() as session:
            query = select(Source).where(Source.enabled.is_(True))
            if not forced:
                query = query.where(or_(Source.next_fetch_at.is_(None), Source.next_fetch_at <= now))
            due = (await session.scalars(query)).all()
            due_ids = [s.id for s in due]

        new_ids: list[int] = []
        if due_ids:
            sem = asyncio.Semaphore(self.settings.max_concurrent_fetches)

            async def one(source_id: int) -> list[int]:
                async with sem, SessionLocal() as s:
                    src = await s.get(Source, source_id)
                    return await pipeline.fetch_and_ingest(s, src, self.http)

            for res in await asyncio.gather(*(one(i) for i in due_ids), return_exceptions=True):
                if isinstance(res, list):
                    new_ids.extend(res)
                else:
                    log.error("fetch_task_error", error=str(res))

        async with SessionLocal() as session:
            touched = await pipeline.assign_stories(session, new_ids)
            needs_rescore = bool(touched) or forced or now - self.last_rescore >= RESCORE_EVERY
            if needs_rescore:
                # Primera puntuación para que la IA priorice el TOP.
                radar = await pipeline.build_radar(session)
                await pipeline.rescore_recent(session, radar)
            # Reintenta pendientes de IA en cada tick (p. ej. tras un fallo temporal del proveedor).
            ai_touched = await pipeline.process_ai_batch(session, self.provider)
            if not needs_rescore and not ai_touched:
                await self._write_status(session, due_ids, len(new_ids))
                return
            radar = await pipeline.build_radar(session)
            top = await pipeline.rescore_recent(session, radar)
            self.last_rescore = now

            await r.set(RADAR_KEY, json.dumps(radar, default=str))
            previous_top = json.loads(await r.get(TOP10_KEY) or "[]")
            await r.set(TOP10_KEY, json.dumps(top["top10"]))
            await self._write_status(session, due_ids, len(new_ids))
            await cache_invalidate()
            await self._notify(session, touched, previous_top, top["top10"], ai_touched)

    async def _notify(self, session, new_story_ids: set[int], prev_top: list[int], top: list[int],
                      ai_touched: set[int]) -> None:
        if new_story_ids:
            stories = (await session.scalars(
                select(Story).where(Story.id.in_(new_story_ids)).order_by(Story.score.desc())
            )).all()
            await publish_event("new_stories", {"count": len(stories), "ids": [s.id for s in stories]})
            breaking = [s for s in stories if s.tier == 1 and s.is_breaking]
            for s in breaking[:3]:
                await session.refresh(s, ["lead_article"])
                lead = s.lead_article
                await publish_event("breaking", {
                    "slug": s.slug,
                    "title": (lead.title_es or lead.original_title) if lead else s.slug,
                    "source": lead.publisher if lead else None,
                })
        if top != prev_top:
            await publish_event("top_updated", {"top10": top, "hero_changed": bool(top) and (
                not prev_top or top[0] != prev_top[0])})
        if ai_touched:
            await publish_event("summaries_ready", {"ids": list(ai_touched)})
        await publish_event("radar_updated", {})

    async def _write_status(self, session, due_ids: list[int], new_count: int) -> None:
        r = get_redis()
        last_success = (await session.scalars(
            select(Source.last_success_at).where(Source.last_success_at.is_not(None))
            .order_by(Source.last_success_at.desc()).limit(1)
        )).first()
        status = {
            "last_cycle_at": datetime.now(timezone.utc).isoformat(),
            "last_source_success_at": last_success.isoformat() if last_success else None,
            "sources_checked_last_cycle": len(due_ids),
            "new_articles_last_cycle": new_count,
            "poll_interval_seconds": self.settings.default_poll_seconds,
            "tick_seconds": self.settings.scheduler_tick_seconds,
        }
        await r.set(STATUS_KEY, json.dumps(status))
        if due_ids:
            await publish_event("status", status)


async def main() -> None:
    setup_logging()
    worker = Worker()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, worker.stop.set)
        except NotImplementedError:  # Windows
            pass
    await worker.run()
    log.info("worker_stopped")


if __name__ == "__main__":
    asyncio.run(main())
