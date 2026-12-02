"""Actualizaciones desde el portal: versión, changelog, consulta a GitHub y cola de trabajos."""
import httpx
import pytest
import respx

from app import updates

CHANGELOG = """# Historial
## [1.3.0] - 2026-12-20
- Nueva sección de podcasts
## [1.2.0] - 2026-12-10
- Mejoras de rendimiento
* Corrección del buscador
## [1.1.0] - 2026-12-01
- Actualizaciones desde el portal
"""


def test_parse_version_and_compare():
    assert updates.parse_version("v1.10.0") > updates.parse_version("1.9.9")
    assert updates.parse_version("2") == (2, 0, 0)


def test_parse_changelog():
    entries = updates.parse_changelog(CHANGELOG)
    assert [e["version"] for e in entries] == ["1.3.0", "1.2.0", "1.1.0"]
    assert entries[1]["changes"] == ["Mejoras de rendimiento", "Corrección del buscador"]
    assert entries[0]["date"] == "2026-12-20"


@pytest.mark.integration
async def test_check_and_enqueue(monkeypatch):
    from app.redis_client import get_redis
    r = get_redis()
    await r.delete(updates.CHECK_CACHE_KEY, updates.STATUS_KEY, updates.QUEUE_KEY, updates.HEARTBEAT_KEY)
    monkeypatch.setattr(updates, "current_version", lambda: "1.1.0")
    base = "https://raw.githubusercontent.com/Erickdo/nodo/main"
    with respx.mock() as m:
        m.get(f"{base}/VERSION").mock(return_value=httpx.Response(200, text="1.3.0\n"))
        m.get(f"{base}/CHANGELOG.md").mock(return_value=httpx.Response(200, text=CHANGELOG))
        info = await updates.check_for_update(force=True)
    assert info["update_available"] and info["latest_version"] == "1.3.0"
    assert [c["version"] for c in info["changelog"]] == ["1.3.0", "1.2.0"]

    # Sin el servicio updater en marcha no se encola nada.
    res = await updates.enqueue_update("1.3.0")
    assert not res["ok"] and "updater" in res["reason"]

    await r.set(updates.HEARTBEAT_KEY, "x", ex=30)
    assert (await updates.enqueue_update("1.3.0"))["ok"]
    assert (await updates.job_state())["status"] == "queued"
    assert not (await updates.enqueue_update("1.3.0"))["ok"]  # no se duplican trabajos
    assert await r.llen(updates.QUEUE_KEY) == 1
    await r.delete(updates.STATUS_KEY, updates.QUEUE_KEY, updates.HEARTBEAT_KEY, updates.CHECK_CACHE_KEY)


@pytest.mark.integration
async def test_update_endpoints_require_token():
    from app.main import app
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        assert (await c.get("/api/v1/admin/update")).status_code == 401
        assert (await c.post("/api/v1/admin/update", json={})).status_code == 401
        assert (await c.get("/api/v1/admin/verify", headers={"X-Admin-Token": "test-admin"})).status_code == 200
        status = (await c.get("/api/v1/status")).json()
        assert status["version"] == updates.current_version()
