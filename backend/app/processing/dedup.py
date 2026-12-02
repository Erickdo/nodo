"""Detección de duplicados y agrupación en historias.

Nivel 1 (exacto): URL canónica única en la BD.
Nivel 2 (mismo acontecimiento): similitud de títulos (Jaccard sobre tokens normalizados)
reforzada por entidades compartidas, dentro de una ventana temporal (48 h por defecto).
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.processing.text import jaccard


@dataclass
class ClusterCandidate:
    story_id: int
    tokens: set[str]
    entities: set[str]
    published_at: datetime
    titles_tokens: list[set[str]] = field(default_factory=list)


def same_event(tokens_a: set[str], ents_a: set[str], tokens_b: set[str], ents_b: set[str]) -> tuple[bool, float]:
    sim = jaccard(tokens_a, tokens_b)
    shared_tokens = len(tokens_a & tokens_b)
    shared_ents = len(ents_a & ents_b)
    if sim >= 0.5 and shared_tokens >= 3:
        return True, sim
    if sim >= 0.3 and shared_ents >= 1 and shared_tokens >= 4:
        return True, sim
    if sim >= 0.22 and shared_ents >= 2 and shared_tokens >= 4:
        return True, sim
    return False, sim


def find_story(tokens: set[str], entities: set[str], published_at: datetime,
               candidates: list[ClusterCandidate], window_hours: int = 48) -> int | None:
    """Devuelve el story_id más parecido o None si es un acontecimiento nuevo."""
    best_id, best_sim = None, 0.0
    window = timedelta(hours=window_hours)
    for cand in candidates:
        if abs(published_at - cand.published_at) > window:
            continue
        for cand_tokens in cand.titles_tokens or [cand.tokens]:
            ok, sim = same_event(tokens, entities, cand_tokens, cand.entities)
            if ok and sim > best_sim:
                best_id, best_sim = cand.story_id, sim
    return best_id
