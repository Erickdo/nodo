"""Esquema inicial de NODO

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-01
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    # unaccent() no es IMMUTABLE; este envoltorio permite usarlo en índices.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION nx_unaccent(text) RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT AS
        $$ SELECT public.unaccent('public.unaccent', $1) $$;
        """
    )

    op.create_table(
        "sources",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("key", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(128), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("homepage", sa.Text, nullable=False, server_default=""),
        sa.Column("language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("credibility", sa.Float, nullable=False, server_default="0.7"),
        sa.Column("category_hint", sa.String(64)),
        sa.Column("is_official", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("is_aggregator", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("enabled", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("disabled_reason", sa.Text),
        sa.Column("poll_interval_seconds", sa.Integer, nullable=False, server_default="600"),
        sa.Column("etag", sa.Text),
        sa.Column("last_modified", sa.Text),
        sa.Column("last_fetched_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("next_fetch_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text),
        sa.Column("consecutive_failures", sa.Integer, nullable=False, server_default="0"),
        sa.Column("total_items", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_sources_key", "sources", ["key"])

    op.create_table(
        "stories",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("slug", sa.String(200), nullable=False, unique=True),
        sa.Column("lead_article_id", sa.Integer),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("entities", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("first_published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("article_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("source_count", sa.Integer, nullable=False, server_default="1"),
        sa.Column("importance", sa.Float, nullable=False, server_default="0.3"),
        sa.Column("score", sa.Float, nullable=False, server_default="0"),
        sa.Column("score_breakdown", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("tier", sa.SmallInteger, nullable=False, server_default="3"),
        sa.Column("is_breaking", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("needs_review", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    for col in ("slug", "category", "first_published_at", "last_published_at", "score", "tier", "is_breaking"):
        op.create_index(f"ix_stories_{col}", "stories", [col])
    op.create_index("ix_stories_entities", "stories", ["entities"], postgresql_using="gin")

    op.create_table(
        "articles",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_id", sa.Integer, sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("story_id", sa.Integer, sa.ForeignKey("stories.id", ondelete="SET NULL")),
        sa.Column("url", sa.Text, nullable=False),
        sa.Column("canonical_url", sa.Text, nullable=False, unique=True),
        sa.Column("original_title", sa.Text, nullable=False),
        sa.Column("original_excerpt", sa.Text, nullable=False, server_default=""),
        sa.Column("original_language", sa.String(8), nullable=False, server_default="en"),
        sa.Column("publisher", sa.String(160), nullable=False),
        sa.Column("publisher_domain", sa.String(160), nullable=False),
        sa.Column("credibility", sa.Float, nullable=False, server_default="0.6"),
        sa.Column("author", sa.String(255)),
        sa.Column("image_url", sa.Text),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at_estimated", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("signals", postgresql.JSONB, nullable=False, server_default="{}"),
        sa.Column("title_tokens", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("category_source", sa.String(16), nullable=False, server_default="rules"),
        sa.Column("entities", postgresql.JSONB, nullable=False, server_default="[]"),
        sa.Column("importance", sa.Float, nullable=False, server_default="0.3"),
        sa.Column("title_es", sa.Text),
        sa.Column("summary_es", sa.Text),
        sa.Column("ai_status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("ai_attempts", sa.SmallInteger, nullable=False, server_default="0"),
        sa.Column("ai_model", sa.String(64)),
        sa.Column("ai_error", sa.Text),
        sa.Column("verification_status", sa.String(16), nullable=False, server_default="unchecked"),
        sa.Column("verification_note", sa.Text),
        sa.Column("url_hash", sa.BigInteger, nullable=False),
        sa.Column("search_vector", postgresql.TSVECTOR),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    for col in ("source_id", "story_id", "publisher_domain", "published_at", "collected_at",
                "category", "ai_status", "url_hash"):
        op.create_index(f"ix_articles_{col}", "articles", [col])
    op.create_index("ix_articles_search", "articles", ["search_vector"], postgresql_using="gin")
    op.create_index("ix_articles_entities", "articles", ["entities"], postgresql_using="gin")
    op.execute(
        "CREATE INDEX ix_articles_title_trgm ON articles USING gin "
        "(nx_unaccent(lower(coalesce(title_es,'') || ' ' || original_title)) gin_trgm_ops)"
    )

    op.create_foreign_key(
        "fk_story_lead_article", "stories", "articles", ["lead_article_id"], ["id"], ondelete="SET NULL"
    )

    # Vector de búsqueda mantenido por trigger: títulos y resúmenes (es + original), entidades y fuente.
    op.execute(
        """
        CREATE OR REPLACE FUNCTION nx_articles_search_update() RETURNS trigger AS $$
        BEGIN
          NEW.search_vector :=
              setweight(to_tsvector('simple', nx_unaccent(lower(coalesce(NEW.title_es, '')))), 'A')
           || setweight(to_tsvector('simple', nx_unaccent(lower(coalesce(NEW.original_title, '')))), 'A')
           || setweight(to_tsvector('simple', nx_unaccent(lower(coalesce(
                  (SELECT string_agg(e->>'name', ' ') FROM jsonb_array_elements(NEW.entities) e), '')))), 'A')
           || setweight(to_tsvector('simple', nx_unaccent(lower(coalesce(NEW.summary_es, '')))), 'B')
           || setweight(to_tsvector('simple', nx_unaccent(lower(coalesce(NEW.original_excerpt, '')))), 'C')
           || setweight(to_tsvector('simple', nx_unaccent(lower(coalesce(NEW.publisher, '')))), 'D');
          RETURN NEW;
        END
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_articles_search BEFORE INSERT OR UPDATE OF
          title_es, original_title, summary_es, original_excerpt, entities, publisher
        ON articles FOR EACH ROW EXECUTE FUNCTION nx_articles_search_update();
        """
    )

    op.create_table(
        "ingestion_runs",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_id", sa.Integer, sa.ForeignKey("sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("http_status", sa.Integer),
        sa.Column("items_found", sa.Integer, nullable=False, server_default="0"),
        sa.Column("items_new", sa.Integer, nullable=False, server_default="0"),
        sa.Column("duration_ms", sa.Integer, nullable=False, server_default="0"),
        sa.Column("error", sa.Text),
    )
    op.create_index("ix_ingestion_runs_source_id", "ingestion_runs", ["source_id"])
    op.create_index("ix_ingestion_runs_started_at", "ingestion_runs", ["started_at"])


def downgrade() -> None:
    op.drop_table("ingestion_runs")
    op.drop_constraint("fk_story_lead_article", "stories", type_="foreignkey")
    op.execute("DROP TRIGGER IF EXISTS trg_articles_search ON articles")
    op.execute("DROP FUNCTION IF EXISTS nx_articles_search_update()")
    op.drop_table("articles")
    op.drop_table("stories")
    op.drop_table("sources")
    op.execute("DROP FUNCTION IF EXISTS nx_unaccent(text)")
