"""Seguridad: cabeceras HTTP, XSS en datos de fuentes externas, validación de entradas y panel de administración."""
import httpx
import pytest

from app.ingestion.base import RawItem
from app.security import clean_text, safe_http_url


@pytest.mark.parametrize("bad", [
    "javascript:alert(1)", "JaVaScRiPt:alert(1)", " javascript:alert(1)", "data:text/html,<script>alert(1)</script>",
    "vbscript:msgbox(1)", "/relative/path", "//evil.com/x", "https://ok.com/\"onmouseover=alert(1)", "", None,
])
def test_unsafe_urls_rejected(bad):
    assert safe_http_url(bad) is None


def test_safe_urls_kept():
    assert safe_http_url("https://www.theverge.com/2026/12/1/news?x=1") == "https://www.theverge.com/2026/12/1/news?x=1"


def test_clean_text_removes_tags_and_controls():
    assert clean_text('<script>alert("x")</script>Hola‮ mundo\x00') == 'alert("x")Hola mundo'
    assert clean_text("<img src=x onerror=alert(1)>Título") == "Título"
    assert len(clean_text("a" * 500, 200)) == 200


@pytest.mark.integration
async def test_ingest_sanitizes_external_data():
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import Article, Source
    from app.services.pipeline import ingest_items
    async with SessionLocal() as s:
        src = (await s.scalars(select(Source).limit(1))).first()
        if src is None:
            src = Source(key="sec-test", name="Sec", kind="rss", url="https://sec.test/feed", homepage="https://sec.test",
                         credibility=0.8, poll_interval_seconds=600, consecutive_failures=0, total_items=0)
            s.add(src)
            await s.flush()
        ids = await ingest_items(s, src, [
            RawItem(url="javascript:alert(1)", title="Malicioso", publisher="X"),
            RawItem(url="https://sec.test/ok-xss", title='<script>alert(1)</script>Noticia <b>segura</b>',
                    publisher="<i>Medio</i>", excerpt="<img src=x onerror=alert(1)>Texto",
                    image_url="javascript:alert(2)"),
        ])
        await s.commit()
        arts = (await s.scalars(select(Article).where(Article.id.in_(ids)))).all()
    assert len(arts) == 1
    a = arts[0]
    assert "<" not in a.original_title and a.original_title.endswith("Noticia segura")
    assert a.original_excerpt == "Texto" and a.publisher == "Medio" and a.image_url is None


@pytest.mark.integration
async def test_security_headers_and_admin_protection():
    from app.main import app
    from app.redis_client import get_redis
    await get_redis().delete("nodo:admin:fails:127.0.0.1")
    transport = httpx.ASGITransport(app=app, client=("127.0.0.1", 1234))
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as c:
        r = await c.get("/api/v1/categories")
        for h in ("strict-transport-security", "content-security-policy", "x-frame-options",
                  "x-content-type-options", "referrer-policy", "permissions-policy"):
            assert h in r.headers, h
        assert r.headers["x-frame-options"] == "DENY" and r.headers["x-content-type-options"] == "nosniff"

        # Validación en el servidor
        assert (await c.get("/api/v1/search", params={"source": "<script>"})).status_code == 422
        assert (await c.get("/api/v1/search", params={"q": "<b></b>"})).status_code == 422  # queda vacío tras limpiar
        ok = {"X-Admin-Token": "test-admin"}
        assert (await c.post("/api/v1/admin/update", json={"target_version": "1.0.0; rm -rf /"}, headers=ok)).status_code == 422
        assert (await c.patch("/api/v1/admin/sources/..%2Fetc", json={"enabled": False}, headers=ok)).status_code in (404, 422)

        # Bloqueo tras 10 intentos fallidos
        for _ in range(10):
            assert (await c.get("/api/v1/admin/verify", headers={"X-Admin-Token": "mala-clave-123456"})).status_code == 401
        assert (await c.get("/api/v1/admin/verify", headers=ok)).status_code == 429
    await get_redis().delete("nodo:admin:fails:127.0.0.1")
