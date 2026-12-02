"""API pública v1."""
import asyncio
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.categories import CATEGORIES, CATEGORY_BY_SLUG
from app.config import get_settings
from app.db import get_session
from app.models import IngestionRun, Source, Story
from app.redis_client import EVENTS_CHANNEL, cache_get_json, cache_set_json, get_redis
from app.services import queries
from app import updates
from app.security import DOMAIN_RE, SOURCE_KEY_RE, VERSION_RE, clean_text, verify_admin
from pydantic import Field

router = APIRouter(prefix="/api/v1")
CACHE_TTL = 30


async def _cached(key: str, producer, ttl: int = CACHE_TTL):
    full = f"nodo:cache:{key}"
    hit = await cache_get_json(full)
    if hit is not None:
        return hit
    value = await producer()
    await cache_set_json(full, value, ttl)
    return value


def _check_category(slug: str | None) -> None:
    if slug and slug not in CATEGORY_BY_SLUG:
        raise HTTPException(404, "Categoría no encontrada")


# ------------------------------------------------------------------ portada
@router.get("/home")
async def home(session: AsyncSession = Depends(get_session)):
    async def build():
        status = await queries.platform_status(session)
        if not status["configured"]:
            return {"status": status, "sources": await queries.sources_status(session)}
        radar = await queries.radar(session)
        return {
            "status": status,
            "hero": await queries.hero(session),
            "breaking": await queries.breaking(session),
            "top10": await queries.top10(session),
            "latest": await queries.latest(session, limit=20),
            "categories": await queries.by_category(session),
            "radar": {k: radar.get(k) for k in ("generated_at", "topics", "total_stories_24h")}
                     | {"topics": radar.get("topics", [])[:12]},
        }
    return await _cached("home", build)


@router.get("/top")
async def top(session: AsyncSession = Depends(get_session)):
    return await _cached("top10", lambda: queries.top10(session))


@router.get("/breaking")
async def breaking(session: AsyncSession = Depends(get_session)):
    return await _cached("breaking", lambda: queries.breaking(session))


@router.get("/stories")
async def stories(
    category: str | None = None,
    before: datetime | None = None,
    since: datetime | None = Query(None, description="Solo historias creadas después de esta fecha (feed en vivo)"),
    limit: int = Query(30, ge=1, le=100),
    session: AsyncSession = Depends(get_session),
):
    _check_category(category)
    return await queries.latest(session, limit=limit, before=before, since=since, category=category)


@router.get("/stories/{slug}")
async def story_detail(slug: str, session: AsyncSession = Depends(get_session)):
    story = await queries.get_story(session, slug)
    if not story or not story.lead_article:
        raise HTTPException(404, "Noticia no encontrada")
    data = queries.serialize_story(story, detail=True)
    data["related"] = await queries.related(session, story)
    return data


@router.post("/stories/{slug}/summarize")
async def summarize(slug: str, request: Request, session: AsyncSession = Depends(get_session)):
    """Genera el resumen en español al momento si la noticia aún no lo tiene."""
    settings = get_settings()
    if not settings.ai_enabled:
        raise HTTPException(503, "La IA no está configurada")
    story = await queries.get_story(session, slug)
    if not story or not story.lead_article:
        raise HTTPException(404, "Noticia no encontrada")
    if story.lead_article.ai_status != "done":
        r = get_redis()
        minute_key = f"nodo:ondemand:{datetime.now(timezone.utc):%Y%m%d%H%M}"
        used = await r.incr(minute_key)
        await r.expire(minute_key, 120)
        if used > settings.ai_on_demand_per_minute:
            raise HTTPException(429, "Demasiadas solicitudes de resumen; inténtalo en un minuto")
        from app.processing.ai import build_provider
        from app.services.pipeline import summarize_now
        client = request.app.state.ai_http
        await summarize_now(session, build_provider(client), story.lead_article.id)
        session.expire_all()
        story = await queries.get_story(session, slug)
    return queries.serialize_story(story, detail=True)


# ------------------------------------------------------------------ categorías, búsqueda, radar
@router.get("/categories")
async def categories():
    return [{"slug": c.slug, "name": c.name, "name_en": c.name_en, "description": c.description} for c in CATEGORIES]


@router.get("/categories/{slug}")
async def category_detail(slug: str, limit: int = Query(30, le=100), before: datetime | None = None,
                          session: AsyncSession = Depends(get_session)):
    _check_category(slug)
    c = CATEGORY_BY_SLUG[slug]
    return {"slug": c.slug, "name": c.name, "description": c.description,
            "stories": await queries.latest(session, limit=limit, before=before, category=slug)}


@router.get("/search")
async def search(
    q: str | None = Query(None, max_length=200),
    category: str | None = None,
    source: str | None = None,
    entity: str | None = Query(None, max_length=80),
    date_from: datetime | None = Query(None, alias="from"),
    date_to: datetime | None = Query(None, alias="to"),
    sort: str = Query("relevance", pattern="^(relevance|date)$"),
    page: int = Query(1, ge=1, le=100),
    page_size: int = Query(20, ge=1, le=50),
    session: AsyncSession = Depends(get_session),
):
    _check_category(category)
    # Validación en el servidor (aunque el navegador ya lo valide): sin etiquetas ni caracteres de control.
    q = clean_text(q, 200) or None
    entity = clean_text(entity, 80) or None
    if source and not DOMAIN_RE.match(source):
        raise HTTPException(422, "Fuente no válida")
    if date_from and date_to and date_from > date_to:
        raise HTTPException(422, "La fecha inicial es posterior a la final")
    if not any([q, category, source, entity, date_from, date_to]):
        raise HTTPException(422, "Indica al menos un criterio de búsqueda")
    return await queries.search(session, q, category, source, entity, date_from, date_to, sort, page, page_size)


@router.get("/radar")
async def radar(session: AsyncSession = Depends(get_session)):
    return await queries.radar(session)


@router.get("/trends")
async def trends(session: AsyncSession = Depends(get_session)):
    data = await queries.radar(session)
    return data.get("topics", [])[:15]


# ------------------------------------------------------------------ estado y fuentes
@router.get("/status")
async def status(session: AsyncSession = Depends(get_session)):
    return await queries.platform_status(session)


@router.get("/sources")
async def sources(session: AsyncSession = Depends(get_session)):
    return await queries.sources_status(session)


@router.get("/sitemap")
async def sitemap(session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Story.slug, Story.last_published_at).where(Story.lead_article_id.is_not(None))
        .order_by(Story.last_published_at.desc()).limit(5000)
    )).all()
    return [{"slug": s, "updated_at": u.isoformat()} for s, u in rows]


# ------------------------------------------------------------------ tiempo real (SSE)
@router.get("/stream")
async def stream(request: Request):
    """Server-Sent Events: el worker publica en Redis y aquí se reenvía al navegador."""
    async def events():
        pubsub = get_redis().pubsub()
        await pubsub.subscribe(EVENTS_CHANNEL)
        try:
            yield "retry: 5000\n\n"
            yield f"event: hello\ndata: {json.dumps({'at': datetime.now(timezone.utc).isoformat()})}\n\n"
            idle = 0.0
            while not await request.is_disconnected():
                msg = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
                if msg and msg.get("type") == "message":
                    payload = json.loads(msg["data"])
                    yield f"event: {payload['type']}\ndata: {json.dumps(payload['data'])}\n\n"
                    idle = 0.0
                else:
                    idle += 1.0
                    if idle >= 15:
                        yield ": ping\n\n"
                        idle = 0.0
                await asyncio.sleep(0)
        finally:
            await pubsub.unsubscribe(EVENTS_CHANNEL)
            await pubsub.aclose()

    return StreamingResponse(events(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive",
    })


# ------------------------------------------------------------------ administración
require_admin = verify_admin  # clave en tiempo constante + bloqueo por intentos fallidos (app/security.py)


class SourceToggle(BaseModel):
    enabled: bool


@router.post("/admin/refresh", dependencies=[Depends(require_admin)])
async def admin_refresh():
    await get_redis().set("nodo:worker:refresh_requested", "1", ex=600)
    return {"ok": True, "message": "Actualización solicitada; el worker la ejecutará en segundos."}


@router.patch("/admin/sources/{key}", dependencies=[Depends(require_admin)])
async def admin_toggle_source(key: str, body: SourceToggle, session: AsyncSession = Depends(get_session)):
    if not SOURCE_KEY_RE.match(key):
        raise HTTPException(422, "Clave de fuente no válida")
    src = (await session.scalars(select(Source).where(Source.key == key))).first()
    if not src:
        raise HTTPException(404, "Fuente no encontrada")
    src.enabled = body.enabled
    src.disabled_reason = None if body.enabled else "admin: desactivada manualmente"
    if body.enabled:
        src.next_fetch_at = None
    await session.commit()
    return {"key": key, "enabled": src.enabled}


@router.get("/admin/runs", dependencies=[Depends(require_admin)])
async def admin_runs(limit: int = Query(50, le=500), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(IngestionRun, Source.key).join(Source, Source.id == IngestionRun.source_id)
        .order_by(IngestionRun.started_at.desc()).limit(limit)
    )).all()
    return [{"source": key, "status": r.status, "http_status": r.http_status, "items_found": r.items_found,
             "items_new": r.items_new, "duration_ms": r.duration_ms, "error": r.error,
             "started_at": r.started_at.isoformat()} for r, key in rows]


# ------------------------------------------------------------------ actualizaciones del portal
class UpdateRequest(BaseModel):
    target_version: str | None = Field(None, pattern=VERSION_RE)


@router.get("/admin/verify", dependencies=[Depends(require_admin)])
async def admin_verify():
    return {"ok": True}


@router.get("/admin/update", dependencies=[Depends(require_admin)])
async def admin_update_info(force: bool = False):
    return {**await updates.check_for_update(force=force), "job": await updates.job_state()}


@router.post("/admin/update", dependencies=[Depends(require_admin)])
async def admin_update_apply(body: UpdateRequest):
    result = await updates.enqueue_update(body.target_version)
    if not result["ok"]:
        raise HTTPException(409, result["reason"])
    return {"ok": True, "message": "Actualización en cola"}


@router.get("/admin/update/log", dependencies=[Depends(require_admin)])
async def admin_update_log(start: int = Query(0, ge=0)):
    return {"job": await updates.job_state(), "lines": await updates.read_log(start)}
