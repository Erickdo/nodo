"""Sistema de clasificación TOP NEWS.

score (0-100) = 100 · base · frescura

  base     = 0.35·importancia + 0.25·corroboración + 0.20·credibilidad + 0.20·tendencia
  frescura = 0.35 + 0.65 · 0.5^(edad / vida_media)

- La edad se mide desde la PRIMERA publicación del acontecimiento, no desde la última
  actualización ni desde las visitas. Una noticia antigua solo puede perder puntos.
- No se usan visitas/clics: el interés se mide por menciones en noticias NUEVAS (tendencia)
  y por cuántas fuentes independientes confirman el hecho (corroboración).
- Los niveles TOP además exigen una edad máxima (TOP 1 ≤ 24 h, TOP 2 ≤ 48 h).
"""
import math
from dataclasses import dataclass
from datetime import datetime, timezone

from app.config import Settings


@dataclass
class ScoreInput:
    first_published_at: datetime
    importance: float          # 0-1 (IA o heurística)
    independent_sources: int   # dominios editores distintos
    max_credibility: float     # 0-1
    trend: float               # 0-1
    needs_review: bool = False


@dataclass
class ScoreResult:
    score: float
    tier: int
    is_breaking: bool
    breakdown: dict


def corroboration(n_sources: int) -> float:
    if n_sources <= 1:
        return 0.0
    return min(1.0, math.log2(n_sources) / math.log2(5))


def freshness(age_hours: float, half_life: float) -> float:
    age_hours = max(0.0, age_hours)
    return 0.35 + 0.65 * (0.5 ** (age_hours / half_life))


def compute_score(inp: ScoreInput, settings: Settings, now: datetime | None = None) -> ScoreResult:
    now = now or datetime.now(timezone.utc)
    age_h = max(0.0, (now - inp.first_published_at).total_seconds() / 3600)
    corr = corroboration(inp.independent_sources)
    base = 0.35 * inp.importance + 0.25 * corr + 0.20 * inp.max_credibility + 0.20 * inp.trend
    fresh = freshness(age_h, settings.recency_half_life_hours)
    score = round(100 * base * fresh, 2)
    if inp.needs_review:
        score = round(score * 0.7, 2)  # afirmaciones sin verificar no encabezan la portada

    tier = 3
    if (score >= settings.top1_min_score and age_h <= settings.top1_max_age_hours
            and (inp.independent_sources >= 3 or inp.importance >= 0.85) and not inp.needs_review):
        tier = 1
    elif score >= settings.top2_min_score and age_h <= settings.top2_max_age_hours:
        tier = 2

    is_breaking = age_h <= settings.breaking_max_age_hours and (
        tier == 1 or score >= settings.breaking_min_score
    ) and not inp.needs_review

    return ScoreResult(
        score=score,
        tier=tier,
        is_breaking=is_breaking,
        breakdown={
            "age_hours": round(age_h, 2),
            "importance": round(inp.importance, 3),
            "corroboration": round(corr, 3),
            "credibility": round(inp.max_credibility, 3),
            "trend": round(inp.trend, 3),
            "freshness": round(fresh, 3),
            "sources": inp.independent_sources,
        },
    )
