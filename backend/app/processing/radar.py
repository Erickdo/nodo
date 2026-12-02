"""Radar tecnológico mundial: qué empresas, tecnologías y personas dominan la cobertura.

Se calcula sobre HISTORIAS (acontecimientos deduplicados), no sobre artículos sueltos,
para que una misma noticia replicada en 20 medios no infle artificialmente un tema
más allá de su peso por cobertura (que sí se suma aparte como 'coverage').

Para cada entidad:
- stories_24h: acontecimientos distintos en las últimas 24 h.
- baseline: media diaria de los 6 días anteriores.
- momentum: crecimiento relativo frente a su media ((24h - media) / max(media, 1)).
- coverage_24h: suma de fuentes independientes que cubrieron esos acontecimientos.
- heat: puntuación combinada que ordena el radar.
- hourly: actividad por hora en las últimas 24 h (para la gráfica).
"""
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class StoryLite:
    id: int
    first_published_at: datetime
    entities: list[dict]
    source_count: int
    category: str


def compute_radar(stories: list[StoryLite], now: datetime | None = None, limit: int = 30) -> dict:
    now = now or datetime.now(timezone.utc)
    t24 = now - timedelta(hours=24)

    c24: Counter = Counter()
    cprev: Counter = Counter()
    coverage: Counter = Counter()
    types: dict[str, Counter] = defaultdict(Counter)
    hourly: dict[str, list[int]] = defaultdict(lambda: [0] * 24)
    categories24: Counter = Counter()
    story_ids: dict[str, list[tuple[float, int]]] = defaultdict(list)

    for s in stories:
        recent = s.first_published_at >= t24
        if recent:
            categories24[s.category] += 1
        names = {e["name"]: e.get("type", "tecnologia") for e in s.entities if e.get("name")}
        for name, etype in names.items():
            types[name][etype] += 1
            if recent:
                c24[name] += 1
                coverage[name] += s.source_count
                bucket = 23 - min(23, int((now - s.first_published_at).total_seconds() // 3600))
                hourly[name][bucket] += 1
                story_ids[name].append((s.first_published_at.timestamp(), s.id))
            else:
                cprev[name] += 1

    rows = []
    for name, n24 in c24.items():
        baseline = cprev[name] / 6
        momentum = (n24 - baseline) / max(baseline, 1.0)
        heat = n24 * (1 + math.log1p(max(momentum, 0))) + math.log1p(coverage[name])
        rows.append({
            "name": name,
            "type": types[name].most_common(1)[0][0],
            "stories_24h": n24,
            "baseline_daily": round(baseline, 2),
            "momentum": round(momentum, 2),
            "coverage_24h": coverage[name],
            "heat": round(heat, 3),
            "hourly": hourly[name],
            "story_ids": [sid for _, sid in sorted(story_ids[name], reverse=True)[:6]],
        })
    rows.sort(key=lambda r: r["heat"], reverse=True)
    rows = rows[:limit]
    max_heat = rows[0]["heat"] if rows else 1.0
    for r in rows:
        r["intensity"] = round(r["heat"] / max_heat, 3) if max_heat else 0.0
        if r["baseline_daily"] == 0:
            r["status"] = "nuevo"  # sin cobertura en los 6 días previos
        else:
            r["status"] = "en alza" if r["momentum"] >= 1.0 else ("estable" if r["momentum"] > -0.3 else "a la baja")

    return {
        "generated_at": now.isoformat(),
        "window_hours": 24,
        "topics": rows,
        "companies": [r for r in rows if r["type"] in ("empresa", "organizacion")][:10],
        "technologies": [r for r in rows if r["type"] in ("tecnologia", "producto")][:10],
        "people": [r for r in rows if r["type"] == "persona"][:10],
        "categories_24h": [{"slug": k, "stories": v} for k, v in categories24.most_common()],
        "total_stories_24h": sum(categories24.values()),
    }


def trend_factor_map(radar: dict) -> dict[str, float]:
    """Mapa entidad -> factor 0-1 usado por el algoritmo TOP.

    Se atenúa si el tema tiene pocas noticias: con 1-2 menciones no hay tendencia real,
    aunque sea el tema 'más mencionado' en un día tranquilo.
    """
    return {r["name"]: round(r["intensity"] * min(1.0, r["stories_24h"] / 5), 3) for r in radar.get("topics", [])}


def story_trend(entities: list[dict], factors: dict[str, float]) -> float:
    values = sorted((factors.get(e.get("name", ""), 0.0) for e in entities), reverse=True)
    if not values:
        return 0.0
    return round(min(1.0, values[0] * 0.8 + (values[1] * 0.2 if len(values) > 1 else 0)), 3)
