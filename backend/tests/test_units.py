"""Pruebas unitarias del motor (sin BD)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.config import get_settings
from app.ingestion.base import SourceConfig
from app.ingestion.normalize import canonicalize_url, clean_title, parse_datetime, strip_html, truncate_words
from app.ingestion.registry import publisher_credibility
from app.ingestion.rss import parse_feed
from app.processing.ai import AIError, parse_ai_json
from app.processing.classify import classify, heuristic_importance
from app.processing.dedup import ClusterCandidate, find_story, same_event
from app.processing.entities import extract_entities
from app.processing.radar import StoryLite, compute_radar, story_trend, trend_factor_map
from app.processing.scoring import ScoreInput, compute_score, corroboration
from app.processing.text import tokenize

NOW = datetime(2026, 12, 1, 18, 0, tzinfo=timezone.utc)


# ---------------------------------------------------------------- normalización
def test_canonicalize_removes_tracking_and_www():
    a = canonicalize_url("http://www.example.com/news/story/?utm_source=x&id=5&fbclid=abc#top")
    b = canonicalize_url("https://example.com/news/story?id=5")
    assert a == b == "https://example.com/news/story?id=5"


def test_clean_title_strips_publisher_suffix():
    assert clean_title("Chipmaker posts record revenue - Reuters", "Reuters") == "Chipmaker posts record revenue"
    assert clean_title("<b>Hello</b> &amp; bye") == "Hello & bye"


def test_strip_and_truncate():
    text = strip_html("<p>Uno <a href='#'>dos</a></p> tres " + "palabra " * 200)
    out = truncate_words(text, 100)
    assert len(out) <= 101 and out.endswith("…") and "<" not in out


def test_parse_datetime_formats():
    assert parse_datetime("Tue, 01 Dec 2026 13:33:12 +0000") == datetime(2026, 12, 1, 13, 33, 12, tzinfo=timezone.utc)
    assert parse_datetime(1764595992).tzinfo is not None
    assert parse_datetime("no es fecha") is None


def test_publisher_credibility_by_domain():
    assert publisher_credibility("reuters.com") == 0.95
    assert publisher_credibility("www.bloomberg.com") == 0.95
    assert publisher_credibility("unknown-blog.io") == 0.6


# ---------------------------------------------------------------- RSS
RSS = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/">
<channel><title>Test</title><link>https://example.com</link><description>d</description>
<item><title>Example launches new AI chip</title><link>https://example.com/a?utm_source=rss</link>
<description><![CDATA[<p>The company said the chip is faster.</p>]]></description>
<pubDate>Tue, 01 Dec 2026 13:33:12 +0000</pubDate>
<media:content url="https://cdn.example.com/a.jpg" medium="image" width="1200"/></item>
<item><title>Story without link</title></item>
</channel></rss>"""

GN_RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>GN</title>
<item><title>Chipmaker posts record revenue - Reuters</title><link>https://news.google.com/rss/articles/abc</link>
<source url="https://www.reuters.com">Reuters</source><description>Chipmaker posts record revenue Reuters</description>
<pubDate>Tue, 01 Dec 2026 12:00:00 GMT</pubDate></item></channel></rss>"""


def test_parse_rss_extracts_fields():
    items = parse_feed(RSS, SourceConfig(key="t", name="Test", url="x"))
    assert len(items) == 1
    it = items[0]
    assert it.title == "Example launches new AI chip"
    assert it.image_url == "https://cdn.example.com/a.jpg"
    assert it.excerpt == "The company said the chip is faster."
    assert it.published_at.year == 2026


def test_parse_google_news_uses_original_publisher():
    it = parse_feed(GN_RSS, SourceConfig(key="gn", name="Google News", url="x"))[0]
    assert it.publisher == "Reuters" and it.publisher_url == "https://www.reuters.com"
    assert it.title == "Chipmaker posts record revenue"
    assert it.excerpt == ""  # el extracto repetía el titular


# ---------------------------------------------------------------- entidades y clasificación
def test_entities_detected_with_aliases():
    names = {e["name"] for e in extract_entities("Google Gemini rivals ChatGPT as Nvidia stock climbs; Musk reacts")}
    assert {"Gemini", "Google", "ChatGPT", "NVIDIA", "Elon Musk"} <= names


def test_entities_avoid_false_positives():
    names = {e["name"] for e in extract_entities("An apple a day and the meta discussion about arms")}
    assert "Apple" not in names and "Meta" not in names and "Arm" not in names


@pytest.mark.parametrize("title,expected", [
    ("Ransomware gang claims breach at hospital network", "ciberseguridad"),
    ("OpenAI releases new reasoning model for developers", "inteligencia-artificial"),
    ("SpaceX Starship completes orbital test flight", "espacio-ciencia"),
    ("Fintech startup raises $50 million Series B", "startups"),
    ("Bitcoin hits new high as stablecoin bill advances", "blockchain-fintech"),
    ("Nintendo reveals new games for Switch 2", "gaming"),
    ("Samsung Galaxy phone review: great camera, short battery", "gadgets"),
    ("Humanoid robot startup demos warehouse automation", "robotica"),
])
def test_classify(title, expected):
    assert classify(title) == expected


def test_heuristic_importance_ranks_major_news_higher():
    major = "OpenAI acquires startup in $6 billion deal"
    minor = "Best budget headphones deals this week"
    assert heuristic_importance(major, "", extract_entities(major)) > heuristic_importance(minor, "", [])


# ---------------------------------------------------------------- deduplicación
def test_same_event_across_publishers():
    a = "NVIDIA unveils Rubin GPU at CES keynote"
    b = "Nvidia's Rubin GPU unveiled during CES keynote, promising big gains"
    ea, eb = {e["name"] for e in extract_entities(a)}, {e["name"] for e in extract_entities(b)}
    ok, _ = same_event(set(tokenize(a)), ea, set(tokenize(b)), eb)
    assert ok


def test_different_events_same_company_not_merged():
    a = "Apple releases iOS update fixing battery drain"
    b = "Apple faces EU antitrust fine over App Store rules"
    ea, eb = {e["name"] for e in extract_entities(a)}, {e["name"] for e in extract_entities(b)}
    ok, _ = same_event(set(tokenize(a)), ea, set(tokenize(b)), eb)
    assert not ok


def test_find_story_respects_window():
    t = set(tokenize("Microsoft announces Windows security patch for zero-day"))
    cand = ClusterCandidate(7, t, {"Microsoft"}, NOW - timedelta(hours=100), [t])
    assert find_story(t, {"Microsoft"}, NOW, [cand], window_hours=48) is None
    cand.published_at = NOW - timedelta(hours=5)
    assert find_story(t, {"Microsoft"}, NOW, [cand], window_hours=48) == 7


# ---------------------------------------------------------------- TOP NEWS
def test_corroboration_curve():
    assert corroboration(1) == 0 and corroboration(5) == 1 and 0 < corroboration(2) < corroboration(3)


def test_score_tiers_and_age_penalty():
    s = get_settings()
    big = ScoreInput(NOW - timedelta(hours=1), importance=0.95, independent_sources=6, max_credibility=0.95, trend=0.9)
    r = compute_score(big, s, NOW)
    assert r.tier == 1 and r.is_breaking

    # La misma noticia 30 h después ya no puede ser TOP 1 aunque siga siendo tendencia.
    old = ScoreInput(NOW - timedelta(hours=30), 0.95, 6, 0.95, 1.0)
    r_old = compute_score(old, s, NOW)
    assert r_old.tier != 1 and not r_old.is_breaking and r_old.score < r.score

    # Una noticia de hace 4 días queda en TOP 3 aunque tenga máxima tendencia.
    ancient = ScoreInput(NOW - timedelta(days=4), 1.0, 10, 1.0, 1.0)
    assert compute_score(ancient, s, NOW).tier == 3


def test_unverified_claims_cannot_be_top1():
    s = get_settings()
    rumor = ScoreInput(NOW - timedelta(hours=1), 0.95, 6, 0.95, 0.9, needs_review=True)
    assert compute_score(rumor, s, NOW).tier != 1


def test_single_source_minor_news_is_top3():
    s = get_settings()
    r = compute_score(ScoreInput(NOW - timedelta(hours=2), 0.3, 1, 0.75, 0.0), s, NOW)
    assert r.tier == 3


# ---------------------------------------------------------------- radar
def test_radar_detects_rising_topics():
    stories = []
    sid = 0
    for h in range(8):  # 8 historias de NVIDIA en las últimas 24 h
        sid += 1
        stories.append(StoryLite(sid, NOW - timedelta(hours=h * 2), [{"name": "NVIDIA", "type": "empresa"}], 3, "big-tech"))
    for d in range(1, 7):  # Apple: 2 historias diarias estables en los 6 días previos y 2 hoy
        for _ in range(2):
            sid += 1
            stories.append(StoryLite(sid, NOW - timedelta(days=d, hours=2), [{"name": "Apple", "type": "empresa"}], 2, "big-tech"))
    for _ in range(2):
        sid += 1
        stories.append(StoryLite(sid, NOW - timedelta(hours=3), [{"name": "Apple", "type": "empresa"}], 2, "big-tech"))

    radar = compute_radar(stories, NOW)
    top = radar["topics"][0]
    assert top["name"] == "NVIDIA" and top["status"] == "nuevo" and sum(top["hourly"]) == 8
    apple = next(t for t in radar["topics"] if t["name"] == "Apple")
    assert apple["status"] == "estable"
    factors = trend_factor_map(radar)
    assert story_trend([{"name": "NVIDIA"}], factors) > story_trend([{"name": "Apple"}], factors)


# ---------------------------------------------------------------- IA
def test_parse_ai_json_valid():
    r = parse_ai_json('Aquí está: {"titulo_es": "Título", "resumen_es": "Resumen.", "categoria": "ciberseguridad",'
                      '"entidades": [{"nombre": "CISA", "tipo": "organizacion"}], "importancia": 1.4,'
                      '"verificacion": {"estado": "revisar", "motivo": "rumor"}, "idioma_original": "en"}')
    assert r.category == "ciberseguridad" and r.importance == 1.0 and r.verification_status == "review"


@pytest.mark.parametrize("bad", ["sin json", '{"titulo_es": "", "resumen_es": "x", "categoria": "gaming"}',
                                 '{"titulo_es": "a", "resumen_es": "b", "categoria": "deportes"}'])
def test_parse_ai_json_rejects_invalid(bad):
    with pytest.raises(AIError):
        parse_ai_json(bad)
