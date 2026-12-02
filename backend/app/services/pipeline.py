"""Orquestación: recopilar → normalizar → guardar → clasificar → agrupar → IA → puntuar → publicar."""
import asyncio
import secrets
import time
from datetime import datetime, timedelta, timezone

import httpx
from slugify import slugify
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.ingestion.base import ConnectorError, RawItem, SourceConfig
from app.ingestion.normalize import canonicalize_url, domain_of, url_hash
from app.ingestion.registry import SOURCES, build_connector, publisher_credibility, source_is_available
from app.log import get_logger
from app.security import clean_text, safe_http_url
from app.models import Article, IngestionRun, Source, Story
from app.processing.ai import AIError, AIInput, AIProvider
from app.processing.classify import classify, heuristic_importance
from app.processing.dedup import ClusterCandidate, find_story
from app.processing.entities import extract_entities, merge_entities
from app.processing.radar import StoryLite, compute_radar, story_trend, trend_factor_map
from app.processing.scoring import ScoreInput, compute_score
from app.processing.text import tokenize

log = get_logger("pipeline")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


# --------------------------------------------------------------------------- fuentes
async def sync_sources(session: AsyncSession) -> None:
    """Sincroniza el catálogo de código con la BD sin pisar el estado de salud ni desactivaciones manuales."""
    settings = get_settings()
    existing = {s.key: s for s in (await session.scalars(select(Source))).all()}
    for d in SOURCES:
        available, reason = source_is_available(d, settings)
        src = existing.get(d.key)
        if src is None:
            src = Source(key=d.key, consecutive_failures=0, total_items=0)
            session.add(src)
        src.name, src.kind, src.url, src.homepage = d.name, d.kind, d.url, d.homepage
        src.language, src.credibility, src.category_hint = d.language, d.credibility, d.category_hint
        src.is_official, src.is_aggregator = d.is_official, d.is_aggregator
        src.poll_interval_seconds = d.poll_seconds or settings.default_poll_seconds
        if (src.disabled_reason or "").startswith("admin:"):
            continue
        src.enabled = available
        src.disabled_reason = reason
    await session.commit()


def _next_fetch(src: Source, success: bool, retry_after: float | None = None) -> datetime:
    if success:
        return utcnow() + timedelta(seconds=src.poll_interval_seconds)
    backoff = src.poll_interval_seconds * (2 ** min(src.consecutive_failures, 5))
    backoff = min(backoff, 6 * 3600)
    if retry_after:
        backoff = max(backoff, retry_after)
    return utcnow() + timedelta(seconds=backoff)


async def fetch_and_ingest(session: AsyncSession, src: Source, client: httpx.AsyncClient) -> list[int]:
    """Consulta una fuente aislada. Cualquier error queda registrado y no afecta a otras fuentes."""
    started = time.monotonic()
    run = IngestionRun(source_id=src.id, status="error")
    session.add(run)
    connector = build_connector(src.kind, client)
    cfg = SourceConfig(key=src.key, name=src.name, url=src.url, language=src.language,
                       etag=src.etag, last_modified=src.last_modified)
    src.last_fetched_at = utcnow()
    new_ids: list[int] = []
    try:
        result = await connector.fetch(cfg)
        run.http_status = result.http_status
        run.items_found = len(result.items)
        if result.not_modified:
            run.status = "not_modified"
        else:
            new_ids = await ingest_items(session, src, result.items)
            run.status = "ok"
            src.etag, src.last_modified = result.etag, result.last_modified
        run.items_new = len(new_ids)
        src.last_success_at = utcnow()
        src.last_error = None
        src.consecutive_failures = 0
        src.total_items = (src.total_items or 0) + len(new_ids)
        src.next_fetch_at = _next_fetch(src, True)
    except ConnectorError as exc:
        run.error, run.http_status = str(exc)[:1000], exc.http_status
        src.consecutive_failures = (src.consecutive_failures or 0) + 1
        src.last_error = str(exc)[:1000]
        src.next_fetch_at = _next_fetch(src, False, exc.retry_after)
        log.warning("source_failed", source=src.key, error=str(exc), failures=src.consecutive_failures)
    except Exception as exc:  # noqa: BLE001 — una fuente rota nunca debe tumbar el worker
        run.error = f"{exc.__class__.__name__}: {exc}"[:1000]
        src.consecutive_failures = (src.consecutive_failures or 0) + 1
        src.last_error = run.error
        src.next_fetch_at = _next_fetch(src, False)
        log.exception("source_crashed", source=src.key)
    run.finished_at = utcnow()
    run.duration_ms = int((time.monotonic() - started) * 1000)
    await session.commit()
    if new_ids:
        log.info("source_ingested", source=src.key, new=len(new_ids), found=run.items_found)
    return new_ids


# --------------------------------------------------------------------------- ingesta
async def ingest_items(session: AsyncSession, src: Source, items: list[RawItem]) -> list[int]:
    settings = get_settings()
    now = utcnow()
    oldest = now - timedelta(hours=settings.max_item_age_hours)
    new_ids: list[int] = []
    for item in items:
        # Todo lo que llega de fuentes externas se valida: URLs solo http(s) y texto sin HTML ni caracteres de control.
        item.url = safe_http_url(item.url)
        if not item.url:
            continue
        item.image_url = safe_http_url(item.image_url)
        item.publisher_url = safe_http_url(item.publisher_url)
        item.title = clean_text(item.title, 1000)
        item.excerpt = clean_text(item.excerpt, 600)
        item.publisher = clean_text(item.publisher, 160) or src.name
        item.author = clean_text(item.author, 255) or None
        if not item.title:
            continue
        published = item.published_at
        estimated = False
        if published is None:
            published, estimated = now, True
        if published > now + timedelta(minutes=15):
            published, estimated = now, True  # fechas futuras: no confiables
        if published < oldest:
            continue

        canonical = canonicalize_url(item.url)
        domain = domain_of(item.publisher_url or item.url) if src.is_aggregator else domain_of(src.homepage or item.url)
        credibility = publisher_credibility(domain, 0.55) if src.is_aggregator else src.credibility
        entities = extract_entities(f"{item.title}. {item.excerpt}")
        category = classify(item.title, item.excerpt, src.category_hint)
        importance = heuristic_importance(item.title, item.excerpt, entities, item.signals, src.is_official)

        stmt = (
            pg_insert(Article)
            .values(
                source_id=src.id, url=item.url, canonical_url=canonical, url_hash=url_hash(canonical),
                original_title=item.title[:1000], original_excerpt=item.excerpt,
                original_language=(item.language or src.language or "en")[:8],
                publisher=item.publisher[:160], publisher_domain=domain[:160], credibility=credibility,
                author=(item.author or None) and item.author[:255], image_url=item.image_url,
                published_at=published, published_at_estimated=estimated, signals=item.signals or {},
                title_tokens=tokenize(item.title), category=category, category_source="rules",
                entities=entities, importance=importance,
                ai_status="pending" if get_settings().ai_enabled else "skipped",
            )
            .on_conflict_do_nothing(index_elements=["canonical_url"])
            .returning(Article.id)
        )
        new_id = (await session.execute(stmt)).scalar_one_or_none()
        if new_id is not None:
            new_ids.append(new_id)
        elif item.signals:
            # Duplicado exacto: actualizamos señales (p. ej. puntos de HN), nunca la fecha.
            await session.execute(
                update(Article).where(Article.canonical_url == canonical).values(signals=item.signals)
            )
    await session.flush()
    return new_ids


# --------------------------------------------------------------------------- agrupación
async def assign_stories(session: AsyncSession, article_ids: list[int]) -> set[int]:
    """Agrupa artículos nuevos en historias existentes o crea historias nuevas."""
    if not article_ids:
        return set()
    settings = get_settings()
    since = utcnow() - timedelta(hours=settings.cluster_window_hours + 24)
    rows = (await session.execute(
        select(Article.story_id, Article.title_tokens, Article.entities, Article.published_at)
        .where(Article.story_id.is_not(None), Article.published_at >= since)
    )).all()

    candidates: dict[int, ClusterCandidate] = {}
    for story_id, tokens, ents, published in rows:
        c = candidates.get(story_id)
        if c is None:
            c = candidates[story_id] = ClusterCandidate(story_id, set(), set(), published)
        c.titles_tokens.append(set(tokens))
        c.entities |= {e["name"] for e in ents}
        c.published_at = min(c.published_at, published)

    articles = (await session.scalars(
        select(Article).where(Article.id.in_(article_ids)).order_by(Article.published_at)
    )).all()
    touched: set[int] = set()
    for art in articles:
        tokens, ents = set(art.title_tokens), {e["name"] for e in art.entities}
        story_id = find_story(tokens, ents, art.published_at, list(candidates.values()),
                              settings.cluster_window_hours)
        if story_id is None:
            story = Story(
                slug=f"{slugify(art.original_title, max_length=90, word_boundary=True) or 'noticia'}-{secrets.token_hex(3)}",
                category=art.category, entities=art.entities, first_published_at=art.published_at,
                last_published_at=art.published_at, importance=art.importance, score=0, tier=3,
                score_breakdown={},
            )
            session.add(story)
            await session.flush()
            story_id = story.id
            candidates[story_id] = ClusterCandidate(story_id, tokens, ents, art.published_at, [tokens])
        else:
            candidates[story_id].titles_tokens.append(tokens)
            candidates[story_id].entities |= ents
        art.story_id = story_id
        touched.add(story_id)
    await session.flush()
    for sid in touched:
        await refresh_story(session, sid)
    await session.commit()
    return touched


async def refresh_story(session: AsyncSession, story_id: int) -> None:
    """Recalcula los agregados de una historia a partir de sus artículos."""
    story = await session.get(Story, story_id)
    arts = (await session.scalars(select(Article).where(Article.story_id == story_id))).all()
    if not story or not arts:
        return
    # Artículo principal: el más creíble; a igualdad, con resumen IA y con imagen; luego el primero publicado.
    lead = sorted(
        arts,
        key=lambda a: (-a.credibility, a.ai_status != "done", a.image_url is None, a.published_at),
    )[0]
    story.lead_article_id = lead.id
    story.first_published_at = min(a.published_at for a in arts)
    story.last_published_at = max(a.published_at for a in arts)
    story.article_count = len(arts)
    story.source_count = len({a.publisher_domain for a in arts})
    story.category = lead.category
    story.entities = merge_entities(lead.entities, *[a.entities for a in arts])
    story.importance = max(a.importance for a in arts)
    story.needs_review = lead.verification_status == "review"


# --------------------------------------------------------------------------- IA
async def enable_pending_processing(session: AsyncSession, provider: AIProvider | None) -> int:
    """Al activar la IA o el traductor, las noticias que llegaron sin él pasan a la cola."""
    if provider is None:
        return 0
    res = await session.execute(update(Article).where(Article.ai_status == "skipped").values(ai_status="pending"))
    await session.commit()
    return res.rowcount or 0


async def process_ai_batch(session: AsyncSession, provider: AIProvider | None, limit: int | None = None) -> set[int]:
    """Procesa con IA los artículos pendientes, priorizando las historias con mayor puntuación (TOP primero)."""
    settings = get_settings()
    if provider is None:
        return set()
    limit = limit or (settings.ai_max_per_cycle * (3 if provider.name == "libretranslate" else 1))
    pending = (await session.scalars(
        select(Article)
        .join(Story, Story.id == Article.story_id)
        .where(Article.ai_status == "pending", Article.ai_attempts < settings.ai_max_attempts,
               Story.lead_article_id == Article.id)  # solo el artículo principal de cada historia
        .order_by(Story.score.desc(), Article.published_at.desc())
        .limit(limit)
    )).all()
    if not pending:
        return set()

    sem = asyncio.Semaphore(settings.ai_concurrency)

    async def run(art: Article):
        async with sem:
            return art, await _safe_analyze(provider, art)

    results = await asyncio.gather(*(run(a) for a in pending))
    touched: set[int] = set()
    for art, outcome in results:
        apply_ai_result(art, outcome, provider)
        if art.story_id:
            touched.add(art.story_id)
    await session.flush()
    for sid in touched:
        await refresh_story(session, sid)
    await session.commit()
    return touched


async def _safe_analyze(provider: AIProvider, art: Article):
    try:
        return await provider.analyze(AIInput(
            title=art.original_title, excerpt=art.original_excerpt, publisher=art.publisher,
            language=art.original_language, published_at=art.published_at.isoformat(),
        ))
    except AIError as exc:
        return exc
    except Exception as exc:  # noqa: BLE001
        return AIError(f"{exc.__class__.__name__}: {exc}")


def apply_ai_result(art: Article, outcome, provider: AIProvider) -> None:
    settings = get_settings()
    if isinstance(outcome, AIError) and outcome.transient:
        art.ai_error = str(outcome)[:1000]  # servicio caído o arrancando: se reintenta sin gastar intentos
        return
    art.ai_attempts = (art.ai_attempts or 0) + 1
    if isinstance(outcome, Exception):
        art.ai_error = str(outcome)[:1000]
        if art.ai_attempts >= settings.ai_max_attempts:
            art.ai_status = "failed"
        log.warning("ai_failed", article=art.id, error=art.ai_error)
        return
    art.title_es = clean_text(outcome.title_es, 300) or None
    art.summary_es = clean_text(outcome.summary_es, 800) or None
    if outcome.verification_note:
        outcome.verification_note = clean_text(outcome.verification_note, 300)
    if outcome.category:
        art.category = outcome.category
        art.category_source = "ai"
    art.entities = merge_entities(art.entities, [
        {"name": clean_text(e.get("name"), 80), "type": clean_text(e.get("type"), 20) or "tecnologia"}
        for e in outcome.entities])
    if outcome.importance is not None:
        # Media entre IA y heurística: la IA no puede elevar sola una noticia menor a portada.
        art.importance = round(0.7 * outcome.importance + 0.3 * art.importance, 3)
    art.verification_status = outcome.verification_status
    art.verification_note = outcome.verification_note
    art.original_language = outcome.language or art.original_language
    art.ai_status, art.ai_model, art.ai_error = "done", getattr(provider, "model_name", provider.name), None


async def summarize_now(session: AsyncSession, provider: AIProvider, article_id: int) -> Article | None:
    """Resumen bajo demanda (cuando un lector abre una noticia aún no procesada)."""
    art = await session.get(Article, article_id)
    if art is None or art.ai_status == "done":
        return art
    outcome = await _safe_analyze(provider, art)
    apply_ai_result(art, outcome, provider)
    await session.flush()
    if art.story_id:
        await refresh_story(session, art.story_id)
    await session.commit()
    return art


# --------------------------------------------------------------------------- radar y TOP
async def build_radar(session: AsyncSession) -> dict:
    since = utcnow() - timedelta(days=7)
    rows = (await session.execute(
        select(Story.id, Story.first_published_at, Story.entities, Story.source_count, Story.category)
        .where(Story.first_published_at >= since)
    )).all()
    return compute_radar([StoryLite(*r) for r in rows])


async def rescore_recent(session: AsyncSession, radar: dict, hours: int = 72) -> dict:
    """Recalcula puntuación y nivel TOP de las historias recientes. Devuelve el TOP 10 resultante."""
    settings = get_settings()
    factors = trend_factor_map(radar)
    now = utcnow()
    stories = (await session.scalars(
        select(Story).where(Story.last_published_at >= now - timedelta(hours=hours))
    )).all()
    cred = dict((await session.execute(
        select(Article.story_id, func.max(Article.credibility))
        .where(Article.story_id.in_([s.id for s in stories]))
        .group_by(Article.story_id)
    )).all()) if stories else {}

    for s in stories:
        result = compute_score(ScoreInput(
            first_published_at=s.first_published_at, importance=s.importance,
            independent_sources=s.source_count, max_credibility=cred.get(s.id, 0.6),
            trend=story_trend(s.entities, factors), needs_review=s.needs_review,
        ), settings, now)
        s.score, s.tier, s.is_breaking, s.score_breakdown = (
            result.score, result.tier, result.is_breaking, result.breakdown)
    # Historias que salen de la ventana dejan de ser "última hora".
    await session.execute(
        update(Story).where(Story.last_published_at < now - timedelta(hours=hours), Story.is_breaking.is_(True))
        .values(is_breaking=False)
    )
    await session.commit()
    top = (await session.scalars(
        select(Story.id).where(Story.first_published_at >= now - timedelta(hours=settings.top2_max_age_hours))
        .order_by(Story.score.desc()).limit(10)
    )).all()
    return {"top10": list(top)}
