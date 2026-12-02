"""Modelo de datos.

- Source: cada proveedor (RSS/API) con su estado de salud.
- Article: cada pieza recopilada, conservando SIEMPRE los datos originales.
- Story: agrupación de artículos que cubren el mismo acontecimiento (deduplicación).
  Es la unidad que ve el lector; lleva la puntuación y el nivel TOP.
- IngestionRun: registro de cada consulta a una fuente (monitoreo).
"""
from datetime import datetime

from sqlalchemy import (
    BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, SmallInteger, String, Text, func,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(128))
    kind: Mapped[str] = mapped_column(String(16))  # rss | hackernews | guardian
    url: Mapped[str] = mapped_column(Text)
    homepage: Mapped[str] = mapped_column(Text, default="")
    language: Mapped[str] = mapped_column(String(8), default="en")
    credibility: Mapped[float] = mapped_column(Float, default=0.7)
    category_hint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_official: Mapped[bool] = mapped_column(Boolean, default=False)
    is_aggregator: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    disabled_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    poll_interval_seconds: Mapped[int] = mapped_column(Integer, default=600)

    etag: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_modified: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_fetch_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    consecutive_failures: Mapped[int] = mapped_column(Integer, default=0)
    total_items: Mapped[int] = mapped_column(Integer, default=0)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Story(Base):
    __tablename__ = "stories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    lead_article_id: Mapped[int | None] = mapped_column(
        ForeignKey("articles.id", ondelete="SET NULL", use_alter=True, name="fk_story_lead_article"),
        nullable=True,
    )
    category: Mapped[str] = mapped_column(String(64), index=True)
    entities: Mapped[list] = mapped_column(JSONB, default=list)
    first_published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    last_published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    article_count: Mapped[int] = mapped_column(Integer, default=1)
    source_count: Mapped[int] = mapped_column(Integer, default=1)
    importance: Mapped[float] = mapped_column(Float, default=0.3)
    score: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    score_breakdown: Mapped[dict] = mapped_column(JSONB, default=dict)
    tier: Mapped[int] = mapped_column(SmallInteger, default=3, index=True)
    is_breaking: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    articles: Mapped[list["Article"]] = relationship(
        back_populates="story", foreign_keys="Article.story_id", order_by="Article.published_at"
    )
    lead_article: Mapped["Article | None"] = relationship(foreign_keys=[lead_article_id], post_update=True)


class Article(Base):
    __tablename__ = "articles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    story_id: Mapped[int | None] = mapped_column(ForeignKey("stories.id", ondelete="SET NULL"), index=True)

    # ---- Datos originales (nunca se sobrescriben) ----
    url: Mapped[str] = mapped_column(Text)
    canonical_url: Mapped[str] = mapped_column(Text, unique=True)
    original_title: Mapped[str] = mapped_column(Text)
    original_excerpt: Mapped[str] = mapped_column(Text, default="")  # extracto corto del feed
    original_language: Mapped[str] = mapped_column(String(8), default="en")
    publisher: Mapped[str] = mapped_column(String(160))
    publisher_domain: Mapped[str] = mapped_column(String(160), index=True)
    credibility: Mapped[float] = mapped_column(Float, default=0.6)
    author: Mapped[str | None] = mapped_column(String(255), nullable=True)
    image_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    published_at_estimated: Mapped[bool] = mapped_column(Boolean, default=False)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    signals: Mapped[dict] = mapped_column(JSONB, default=dict)  # p.ej. puntos de Hacker News

    # ---- Procesamiento ----
    title_tokens: Mapped[list] = mapped_column(JSONB, default=list)
    category: Mapped[str] = mapped_column(String(64), index=True)
    category_source: Mapped[str] = mapped_column(String(16), default="rules")  # rules | ai
    entities: Mapped[list] = mapped_column(JSONB, default=list)
    importance: Mapped[float] = mapped_column(Float, default=0.3)
    title_es: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_es: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_status: Mapped[str] = mapped_column(String(16), default="pending", index=True)  # pending|done|failed|skipped
    ai_attempts: Mapped[int] = mapped_column(SmallInteger, default=0)
    ai_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    ai_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(16), default="unchecked")  # unchecked|ok|review
    verification_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    url_hash: Mapped[int] = mapped_column(BigInteger, index=True)
    search_vector: Mapped[str | None] = mapped_column(TSVECTOR, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    source: Mapped[Source] = relationship()
    story: Mapped[Story | None] = relationship(back_populates="articles", foreign_keys=[story_id])


class IngestionRun(Base):
    __tablename__ = "ingestion_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("sources.id", ondelete="CASCADE"), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(16))  # ok | not_modified | error
    http_status: Mapped[int | None] = mapped_column(Integer, nullable=True)
    items_found: Mapped[int] = mapped_column(Integer, default=0)
    items_new: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
