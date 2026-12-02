"""Consultas de lectura y serialización para la API pública."""
import json
from datetime import datetime, timedelta, timezone

from sqlalchemy import Float, and_, cast, func, literal, or_, select
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.categories import CATEGORIES, CATEGORY_BY_SLUG
from app.config import get_settings
from app.models import Article, Source, Story
from app.processing.radar import compute_radar
from app.redis_client import get_redis
from app.updates import current_version

TRENDING_THRESHOLD = 0.5


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat() if dt else None


def serialize_article(a: Article) -> dict:
    return {
        "id": a.id,
        "publisher": a.publisher,
        "domain": a.publisher_domain,
        "url": a.url,
        "original_title": a.original_title,
        "title_es": a.title_es,
        "original_language": a.original_language,
        "published_at": _iso(a.published_at),
        "published_at_estimated": a.published_at_estimated,
        "collected_at": _iso(a.collected_at),
        "signals": a.signals or {},
    }


def serialize_story(s: Story, detail: bool = False) -> dict:
    lead = s.lead_article
    cat = CATEGORY_BY_SLUG.get(s.category)
    breakdown = s.score_breakdown or {}
    data = {
        "id": s.id,
        "slug": s.slug,
        "title": (lead.title_es or lead.original_title) if lead else s.slug,
        "original_title": lead.original_title if lead else None,
        "summary": lead.summary_es if lead else None,
        "source_excerpt": (lead.original_excerpt or None) if lead else None,
        "ai_processed": bool(lead and lead.ai_status == "done"),
        "translated_only": bool(lead and lead.ai_model == "libretranslate"),
        "category": {"slug": s.category, "name": cat.name if cat else s.category},
        "tier": s.tier,
        "score": s.score,
        "is_breaking": s.is_breaking,
        "is_trending": breakdown.get("trend", 0) >= TRENDING_THRESHOLD,
        "image_url": lead.image_url if lead else None,
        "published_at": _iso(s.first_published_at),
        "updated_at": _iso(s.last_published_at),
        "source": {
            "name": lead.publisher, "domain": lead.publisher_domain, "url": lead.url,
        } if lead else None,
        "source_count": s.source_count,
        "article_count": s.article_count,
        "entities": s.entities or [],
        "original_language": lead.original_language if lead else None,
        "verification": {
            "status": lead.verification_status if lead else "unchecked",
            "note": lead.verification_note if lead else None,
        },
    }
    if detail:
        data["articles"] = [serialize_article(a) for a in sorted(s.articles, key=lambda a: a.published_at)]
        data["score_breakdown"] = breakdown
        data["collected_at"] = _iso(lead.collected_at) if lead else None
        data["ai_model"] = lead.ai_model if lead else None
    return data


def _story_query():
    return select(Story).options(selectinload(Story.lead_article)).where(Story.lead_article_id.is_not(None))


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def top10(session: AsyncSession) -> list[dict]:
    settings = get_settings()
    rows = (await session.scalars(
        _story_query().where(Story.first_published_at >= _now() - timedelta(hours=settings.top2_max_age_hours))
        .order_by(Story.score.desc()).limit(10)
    )).all()
    return [serialize_story(s) for s in rows]


async def latest(session: AsyncSession, limit: int = 30, before: datetime | None = None,
                 since: datetime | None = None, category: str | None = None) -> list[dict]:
    q = _story_query().order_by(Story.first_published_at.desc()).limit(min(limit, 100))
    if before:
        q = q.where(Story.first_published_at < before)
    if since:
        q = q.where(Story.created_at > since)
    if category:
        q = q.where(Story.category == category)
    return [serialize_story(s) for s in (await session.scalars(q)).all()]


async def breaking(session: AsyncSession, limit: int = 12) -> list[dict]:
    rows = (await session.scalars(
        _story_query().where(Story.is_breaking.is_(True)).order_by(Story.first_published_at.desc()).limit(limit)
    )).all()
    if len(rows) < 5:  # sin suficientes "última hora": se completa con lo más importante de las últimas 12 h
        extra = (await session.scalars(
            _story_query().where(Story.first_published_at >= _now() - timedelta(hours=12),
                                 Story.id.not_in([s.id for s in rows] or [0]))
            .order_by(Story.score.desc()).limit(limit - len(rows))
        )).all()
        rows = list(rows) + list(extra)
    return [serialize_story(s) for s in rows]


async def hero(session: AsyncSession) -> dict | None:
    """La noticia más importante del momento; si la mejor no tiene imagen y otra casi igual sí, se prefiere esa."""
    rows = (await session.scalars(
        _story_query().where(Story.first_published_at >= _now() - timedelta(hours=36))
        .order_by(Story.score.desc()).limit(5)
    )).all()
    if not rows:
        return None
    best = rows[0]
    if not (best.lead_article and best.lead_article.image_url):
        for s in rows[1:]:
            if s.lead_article and s.lead_article.image_url and s.score >= best.score * 0.9:
                best = s
                break
    return serialize_story(best)


async def by_category(session: AsyncSession, per_category: int = 4) -> list[dict]:
    ranked = (
        select(Story.id, func.row_number().over(
            partition_by=Story.category, order_by=Story.first_published_at.desc()).label("rn"))
        .where(Story.first_published_at >= _now() - timedelta(days=7), Story.lead_article_id.is_not(None))
        .subquery()
    )
    rows = (await session.scalars(
        _story_query().join(ranked, ranked.c.id == Story.id).where(ranked.c.rn <= per_category)
        .order_by(Story.first_published_at.desc())
    )).all()
    grouped: dict[str, list[dict]] = {c.slug: [] for c in CATEGORIES}
    for s in rows:
        grouped.setdefault(s.category, []).append(serialize_story(s))
    return [{"slug": c.slug, "name": c.name, "description": c.description, "stories": grouped[c.slug]}
            for c in CATEGORIES]


async def get_story(session: AsyncSession, slug: str) -> Story | None:
    return (await session.scalars(
        select(Story).options(selectinload(Story.lead_article), selectinload(Story.articles))
        .where(Story.slug == slug)
    )).first()


async def related(session: AsyncSession, story: Story, limit: int = 4) -> list[dict]:
    names = [e["name"] for e in (story.entities or [])[:3]]
    if not names:
        q = _story_query().where(Story.category == story.category)
    else:
        q = _story_query().where(or_(*[Story.entities.contains(cast([{"name": n}], JSONB)) for n in names]))
    rows = (await session.scalars(
        q.where(Story.id != story.id, Story.first_published_at >= _now() - timedelta(days=7))
        .order_by(Story.first_published_at.desc()).limit(limit)
    )).all()
    return [serialize_story(s) for s in rows]


async def search(session: AsyncSession, q: str | None, category: str | None, source: str | None,
                 entity: str | None, date_from: datetime | None, date_to: datetime | None,
                 sort: str = "relevance", page: int = 1, page_size: int = 20) -> dict:
    q = (q or "").strip()[:200]
    page_size = max(1, min(page_size, 50))
    filters = []
    if source:
        filters.append(or_(Article.publisher_domain == source.lower(), Source.key == source))
    if entity:
        filters.append(Article.entities.contains(cast([{"name": entity}], JSONB)))
    if date_from:
        filters.append(Article.published_at >= date_from)
    if date_to:
        filters.append(Article.published_at <= date_to)

    if q:
        folded = func.nx_unaccent(func.lower(q))
        tsq = func.websearch_to_tsquery("simple", folded)
        title_expr = func.nx_unaccent(func.lower(func.coalesce(Article.title_es, "") + " " + Article.original_title))
        rank = func.ts_rank_cd(Article.search_vector, tsq) + func.similarity(title_expr, folded) * 0.5
        filters.append(or_(Article.search_vector.op("@@")(tsq), title_expr.op("%")(folded)))
    else:
        rank = literal(1.0)

    matched = (
        select(Article.story_id.label("story_id"), func.max(rank).label("rank"))
        .join(Source, Source.id == Article.source_id)
        .where(Article.story_id.is_not(None), *filters)
        .group_by(Article.story_id)
        .subquery()
    )
    age_hours = func.extract("epoch", func.now() - Story.last_published_at) / 3600.0
    relevance = cast(matched.c.rank, Float) * (0.5 + 0.5 * func.exp(-age_hours / 72.0))
    base = _story_query().join(matched, matched.c.story_id == Story.id)
    if category:
        base = base.where(Story.category == category)
    order = Story.first_published_at.desc() if sort == "date" or not q else relevance.desc()

    total = (await session.execute(
        select(func.count()).select_from(base.with_only_columns(Story.id).subquery())
    )).scalar_one()
    rows = (await session.scalars(base.order_by(order).offset((page - 1) * page_size).limit(page_size))).all()
    return {"query": q, "total": total, "page": page, "page_size": page_size,
            "results": [serialize_story(s) for s in rows]}


async def radar(session: AsyncSession) -> dict:
    raw = await get_redis().get("nodo:radar")
    if raw:
        return json.loads(raw)
    from app.services.pipeline import build_radar  # evita import circular
    return await build_radar(session)


async def sources_status(session: AsyncSession) -> list[dict]:
    rows = (await session.scalars(select(Source).order_by(Source.enabled.desc(), Source.name))).all()
    return [{
        "key": s.key, "name": s.name, "kind": s.kind, "homepage": s.homepage, "language": s.language,
        "credibility": s.credibility, "enabled": s.enabled, "disabled_reason": s.disabled_reason,
        "is_official": s.is_official, "is_aggregator": s.is_aggregator,
        "poll_interval_seconds": s.poll_interval_seconds,
        "last_fetched_at": _iso(s.last_fetched_at), "last_success_at": _iso(s.last_success_at),
        "next_fetch_at": _iso(s.next_fetch_at), "last_error": s.last_error,
        "consecutive_failures": s.consecutive_failures, "total_items": s.total_items,
        "health": "disabled" if not s.enabled else (
            "pending" if s.last_fetched_at is None else ("ok" if s.consecutive_failures == 0 else "failing")),
    } for s in rows]


async def platform_status(session: AsyncSession) -> dict:
    settings = get_settings()
    enabled = (await session.execute(select(func.count()).where(Source.enabled.is_(True)))).scalar_one()
    healthy = (await session.execute(select(func.count()).where(
        and_(Source.enabled.is_(True), Source.last_success_at.is_not(None), Source.consecutive_failures == 0)
    ))).scalar_one()
    failing = (await session.execute(select(func.count()).where(
        and_(Source.enabled.is_(True), Source.consecutive_failures > 0)))).scalar_one()
    stories_total = (await session.execute(
        select(func.count()).select_from(Story).where(Story.lead_article_id.is_not(None)))).scalar_one()
    stories_24h = (await session.execute(select(func.count()).where(
        Story.first_published_at >= _now() - timedelta(hours=24)))).scalar_one()
    last_success = (await session.execute(select(func.max(Source.last_success_at)))).scalar_one()
    worker = json.loads(await get_redis().get("nodo:status") or "{}")
    return {
        "configured": stories_total > 0,
        "sources_enabled": enabled,
        "sources_healthy": healthy,
        "sources_failing": failing,
        "stories_total": stories_total,
        "stories_24h": stories_24h,
        "last_update": _iso(last_success),
        "last_cycle_at": worker.get("last_cycle_at"),
        "poll_interval_seconds": settings.default_poll_seconds,
        "ai_enabled": settings.ai_enabled,
        "ai_model": (settings.ai_model if settings.ai_mode == "anthropic" else settings.ai_mode)
                    if settings.ai_enabled else None,
        "ai_mode": settings.ai_mode,
        "update_mode": "periodic",
        "version": current_version(),  # no es tiempo real estricto: revisión periódica de fuentes
    }
