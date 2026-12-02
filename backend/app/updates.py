"""Actualizaciones desde el propio portal.

- La versión instalada viene del archivo VERSION (incluido en la imagen al compilar).
- La versión disponible se lee de VERSION y CHANGELOG.md en la rama configurada del repositorio
  público de GitHub (raw.githubusercontent.com, sin token ni límite de API).
- Al pedir la instalación, la API encola un trabajo en Redis; el servicio `updater`
  (con acceso a Docker) hace copia de seguridad, git pull, reconstruye y reinicia los servicios,
  y vuelve a la versión anterior si algo falla. El progreso se publica en Redis.
"""
import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import httpx

from app.config import get_settings
from app.redis_client import get_redis

QUEUE_KEY = "nodo:update:queue"
STATUS_KEY = "nodo:update:status"
LOG_KEY = "nodo:update:log"
HEARTBEAT_KEY = "nodo:updater:heartbeat"
CHECK_CACHE_KEY = "nodo:update:check"

_CANDIDATES = [Path("/app/VERSION"), Path(__file__).resolve().parents[2] / "VERSION"]


@lru_cache
def current_version() -> str:
    for path in _CANDIDATES:
        if path.exists():
            return path.read_text().strip()
    return "0.0.0"


def parse_version(v: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", v or "")
    return tuple(int(n) for n in nums[:3]) + (0,) * (3 - len(nums[:3]))


_SECTION_RE = re.compile(r"^##\s*\[?v?([\d.]+)\]?\s*(?:-\s*(.+))?$", re.M)


def parse_changelog(text: str) -> list[dict]:
    """Devuelve [{version, date, changes:[...]}] en el orden del archivo (más reciente primero)."""
    matches = list(_SECTION_RE.finditer(text or ""))
    out = []
    for i, m in enumerate(matches):
        body = text[m.end(): matches[i + 1].start() if i + 1 < len(matches) else len(text)]
        changes = [ln.strip()[2:].strip() for ln in body.splitlines() if ln.strip().startswith(("- ", "* "))]
        out.append({"version": m.group(1), "date": (m.group(2) or "").strip() or None, "changes": changes})
    return out


async def check_for_update(force: bool = False) -> dict:
    settings = get_settings()
    r = get_redis()
    if not force:
        cached = await r.get(CHECK_CACHE_KEY)
        if cached:
            return json.loads(cached)

    current = current_version()
    result = {
        "repo": settings.update_repo,
        "branch": settings.update_branch,
        "current_version": current,
        "latest_version": None,
        "update_available": False,
        "changelog": [],
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "error": None,
    }
    if not settings.update_repo:
        result["error"] = "UPDATE_REPO no configurado"
        return result

    base = f"https://raw.githubusercontent.com/{settings.update_repo}/{settings.update_branch}"
    try:
        async with httpx.AsyncClient(timeout=10, headers={"Cache-Control": "no-cache"}) as client:
            v = await client.get(f"{base}/VERSION")
            v.raise_for_status()
            latest = v.text.strip()
            c = await client.get(f"{base}/CHANGELOG.md")
            changelog = parse_changelog(c.text) if c.status_code == 200 else []
    except httpx.HTTPError as exc:
        result["error"] = f"No se pudo consultar GitHub: {exc.__class__.__name__}"
        return result

    result["latest_version"] = latest
    result["update_available"] = parse_version(latest) > parse_version(current)
    result["changelog"] = [s for s in changelog if parse_version(s["version"]) > parse_version(current)]
    result["installed_notes"] = next((s for s in changelog if s["version"] == current), None)
    await r.set(CHECK_CACHE_KEY, json.dumps(result), ex=300)
    return result


async def job_state() -> dict:
    r = get_redis()
    status = json.loads(await r.get(STATUS_KEY) or "{}")
    heartbeat = await r.get(HEARTBEAT_KEY)
    return {
        "updater_online": heartbeat is not None,
        "status": status.get("status", "idle"),  # idle | queued | running | success | failed | rolled_back
        "target_version": status.get("target_version"),
        "started_at": status.get("started_at"),
        "finished_at": status.get("finished_at"),
        "message": status.get("message"),
    }


async def read_log(start: int = 0) -> list[str]:
    return await get_redis().lrange(LOG_KEY, start, -1)


async def enqueue_update(target_version: str | None) -> dict:
    r = get_redis()
    state = await job_state()
    if state["status"] in ("queued", "running"):
        return {"ok": False, "reason": "Ya hay una actualización en curso"}
    if not state["updater_online"]:
        return {"ok": False, "reason": "El servicio de actualización (updater) no está en marcha"}
    now = datetime.now(timezone.utc).isoformat()
    await r.delete(LOG_KEY)
    await r.set(STATUS_KEY, json.dumps({"status": "queued", "target_version": target_version, "started_at": now,
                                        "message": "En cola"}))
    await r.rpush(QUEUE_KEY, json.dumps({"target_version": target_version, "requested_at": now}))
    await r.delete(CHECK_CACHE_KEY)
    return {"ok": True}
