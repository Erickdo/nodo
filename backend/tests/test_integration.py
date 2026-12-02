"""Prueba de extremo a extremo: fuentes simuladas (HTTP) → worker → BD → API.

Requiere PostgreSQL y Redis (ver conftest.py). Se simulan las respuestas HTTP de los feeds y de la IA
con respx; todo lo demás (migraciones, SQL, deduplicación, IA, TOP, radar, búsqueda, SSE) es real.
"""
import json
import subprocess
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime

import httpx
import pytest
import respx

from app.ingestion.registry import SourceDef

pytestmark = pytest.mark.integration

NOW = datetime.now(timezone.utc)


def rss(items: list[tuple[str, str, str, float]]) -> bytes:
    body = "".join(
        f"<item><title>{t}</title><link>{link}</link><description>{d}</description>"
        f"<pubDate>{format_datetime(NOW - timedelta(hours=h))}</pubDate></item>"
        for t, link, d, h in items
    )
    return f'<?xml version="1.0"?><rss version="2.0"><channel><title>x</title>{body}</channel></rss>'.encode()


FEED_A = rss([
    ("NVIDIA unveils Rubin GPU at CES keynote", "https://alpha.test/nvidia-rubin?utm_source=rss",
     "The company presented its next GPU generation.", 1),
    ("Ransomware gang claims breach at hospital network", "https://alpha.test/ransomware",
     "Attackers say they stole patient data.", 2),
    ("Old story that should be ignored", "https://alpha.test/old", "Too old.", 24 * 5),
])
FEED_B = rss([
    ("Nvidia's Rubin GPU unveiled during CES keynote, promising big gains", "https://beta.test/rubin",
     "New chips were presented on stage.", 0.5),
    ("OpenAI releases new reasoning model for developers", "https://beta.test/openai-model",
     "The model is available through the API.", 3),
])
FEED_C = rss([
    ("NVIDIA Rubin GPU unveiled at CES keynote", "https://gamma.test/rubin", "Keynote coverage.", 0.8),
])

TEST_SOURCES = [
    SourceDef("alpha", "Alpha Tech", "rss", "https://alpha.test/feed", "https://alpha.test", 0.9),
    SourceDef("beta", "Beta News", "rss", "https://beta.test/feed", "https://beta.test", 0.85),
    SourceDef("gamma", "Gamma Daily", "rss", "https://gamma.test/feed", "https://gamma.test", 0.8),
    SourceDef("broken", "Broken Feed", "rss", "https://broken.test/feed", "https://broken.test", 0.8),
]


def fake_ai(request: httpx.Request) -> httpx.Response:
    prompt = json.loads(request.content)["messages"][0]["content"]
    if "Rubin" in prompt:
        out = {"titulo_es": "NVIDIA presenta la GPU Rubin en su conferencia de CES",
               "resumen_es": "NVIDIA mostró en CES su nueva generación de GPU, llamada Rubin.",
               "categoria": "big-tech", "entidades": [{"nombre": "NVIDIA", "tipo": "empresa"}],
               "importancia": 0.92, "verificacion": {"estado": "ok", "motivo": None}, "idioma_original": "en"}
    elif "Ransomware" in prompt:
        out = {"titulo_es": "Un grupo de ransomware reivindica un ataque a una red hospitalaria",
               "resumen_es": "Los atacantes afirman haber robado datos de pacientes.",
               "categoria": "ciberseguridad", "entidades": [], "importancia": 0.7,
               "verificacion": {"estado": "revisar", "motivo": "Afirmación de los atacantes sin confirmar"},
               "idioma_original": "en"}
    else:
        out = {"titulo_es": "OpenAI lanza un nuevo modelo de razonamiento para desarrolladores",
               "resumen_es": "El modelo está disponible a través de la API.", "categoria": "inteligencia-artificial",
               "entidades": [{"nombre": "OpenAI", "tipo": "empresa"}], "importancia": 0.75,
               "verificacion": {"estado": "ok", "motivo": None}, "idioma_original": "en"}
    return httpx.Response(200, json={"content": [{"type": "text", "text": json.dumps(out, ensure_ascii=False)}]})


@pytest.fixture(scope="module", autouse=True)
async def database(monkeypatch_module):
    import os
    env = {**os.environ}
    subprocess.run(["alembic", "downgrade", "base"], check=False, env=env, capture_output=True)
    subprocess.run(["alembic", "upgrade", "head"], check=True, env=env, capture_output=True)
    from app.redis_client import get_redis
    await get_redis().flushdb()
    monkeypatch_module.setattr("app.services.pipeline.SOURCES", TEST_SOURCES)
    yield


@pytest.fixture(scope="module")
def monkeypatch_module():
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


@pytest.fixture(scope="module")
async def ingested(database):
    from app.worker.main import Worker
    from app.redis_client import get_redis

    with respx.mock(assert_all_called=False) as mock:
        mock.get("https://alpha.test/feed").mock(return_value=httpx.Response(200, content=FEED_A,
                                                                                headers={"ETag": '"v1"'}))
        mock.get("https://beta.test/feed").mock(return_value=httpx.Response(200, content=FEED_B))
        mock.get("https://gamma.test/feed").mock(return_value=httpx.Response(200, content=FEED_C))
        mock.get("https://broken.test/feed").mock(return_value=httpx.Response(500))
        mock.post("https://api.anthropic.com/v1/messages").mock(side_effect=fake_ai)

        worker = Worker()
        from app.db import SessionLocal
        from app.processing.ai import build_provider
        from app.services import pipeline
        async with SessionLocal() as s:
            await pipeline.sync_sources(s)
        async with httpx.AsyncClient() as http, httpx.AsyncClient() as ai_http:
            worker.http, worker.provider = http, build_provider(ai_http)
            await get_redis().set("nodo:worker:refresh_requested", "1")
            await worker.cycle()
            # Segunda pasada: la fuente alpha responde 304 (sin cambios) → no duplica nada.
            mock.get("https://alpha.test/feed").mock(return_value=httpx.Response(304))
            await get_redis().set("nodo:worker:refresh_requested", "1")
            await worker.cycle()
    yield


@pytest.fixture(scope="module")
async def api():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as client:
        app.state.ai_http = httpx.AsyncClient()
        yield client


async def test_dedup_and_story_grouping(ingested):
    from sqlalchemy import func, select
    from app.db import SessionLocal
    from app.models import Article, Story
    async with SessionLocal() as s:
        n_articles = (await s.execute(select(func.count()).select_from(Article))).scalar_one()
        n_stories = (await s.execute(select(func.count()).select_from(Story))).scalar_one()
        rubin = (await s.scalars(select(Story).where(Story.source_count == 3))).one()
    assert n_articles == 5          # la noticia de hace 5 días se descartó; la repetida no se duplicó
    assert n_stories == 3           # las 3 coberturas de Rubin forman un único acontecimiento
    assert rubin.article_count == 3


async def test_failing_source_is_isolated(api, ingested):
    sources = {s["key"]: s for s in (await api.get("/api/v1/sources")).json()}
    assert sources["broken"]["health"] == "failing" and sources["broken"]["consecutive_failures"] >= 1
    assert sources["alpha"]["health"] == "ok" and sources["beta"]["health"] == "ok"


async def test_home_top_and_ai(api, ingested):
    home = (await api.get("/api/v1/home")).json()
    assert home["status"]["configured"] is True
    assert home["hero"]["title"] == "NVIDIA presenta la GPU Rubin en su conferencia de CES"
    assert home["hero"]["tier"] == 1 and home["hero"]["source_count"] == 3
    assert home["hero"]["summary"].startswith("NVIDIA mostró")
    assert [s["tier"] for s in home["top10"]][0] == 1
    titles = {s["title"] for s in home["top10"]}
    assert "OpenAI lanza un nuevo modelo de razonamiento para desarrolladores" in titles

    ransom = next(s for s in home["top10"] if s["category"]["slug"] == "ciberseguridad")
    assert ransom["verification"]["status"] == "review" and ransom["tier"] != 1
    assert any(t["name"] == "NVIDIA" for t in home["radar"]["topics"])


async def test_story_detail_keeps_original_data(api, ingested):
    top = (await api.get("/api/v1/top")).json()
    detail = (await api.get(f"/api/v1/stories/{top[0]['slug']}")).json()
    assert len(detail["articles"]) == 3
    first = detail["articles"][0]
    assert first["url"].startswith("https://") and first["original_title"] and first["published_at"]
    assert detail["collected_at"] and detail["score_breakdown"]["sources"] == 3
    assert (await api.get("/api/v1/stories/no-existe")).status_code == 404


async def test_search(api, ingested):
    res = (await api.get("/api/v1/search", params={"q": "openai"})).json()
    assert res["total"] == 1 and res["results"][0]["category"]["slug"] == "inteligencia-artificial"
    res = (await api.get("/api/v1/search", params={"q": "nvidia rubin"})).json()
    assert res["total"] == 1
    res = (await api.get("/api/v1/search", params={"q": "razonamiento"})).json()  # búsqueda en español
    assert res["total"] == 1
    res = (await api.get("/api/v1/search", params={"entity": "NVIDIA"})).json()
    assert res["total"] == 1
    res = (await api.get("/api/v1/search", params={"category": "ciberseguridad"})).json()
    assert res["total"] == 1
    assert (await api.get("/api/v1/search")).status_code == 422


async def test_categories_radar_status(api, ingested):
    cat = (await api.get("/api/v1/categories/ciberseguridad")).json()
    assert len(cat["stories"]) == 1
    assert (await api.get("/api/v1/categories/deportes")).status_code == 404
    radar = (await api.get("/api/v1/radar")).json()
    assert radar["total_stories_24h"] == 3 and radar["companies"]
    status = (await api.get("/api/v1/status")).json()
    assert status["ai_enabled"] and status["last_update"] and status["update_mode"] == "periodic"


async def test_admin_requires_token(api, ingested):
    assert (await api.post("/api/v1/admin/refresh")).status_code == 401
    ok = await api.post("/api/v1/admin/refresh", headers={"X-Admin-Token": "test-admin"})
    assert ok.status_code == 200
    from app.redis_client import get_redis
    await get_redis().delete("nodo:worker:refresh_requested")


async def test_health(api):
    r = await api.get("/health")
    assert r.status_code == 200 and r.json()["database"] == "ok"
