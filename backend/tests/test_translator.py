"""Traductor local (LibreTranslate): traducción, idioma español sin cambios y tolerancia a caídas."""
import json

import httpx
import pytest
import respx

from app.config import get_settings
from app.processing import ai


@pytest.fixture
def lt_settings(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "ai_provider", "auto")
    monkeypatch.setattr(s, "anthropic_api_key", "")
    monkeypatch.setattr(s, "libretranslate_url", "http://translator:5000")
    yield s


def test_mode_selection(lt_settings, monkeypatch):
    assert lt_settings.ai_mode == "libretranslate"
    monkeypatch.setattr(lt_settings, "anthropic_api_key", "k")
    assert lt_settings.ai_mode == "anthropic"  # con clave, la IA tiene prioridad
    monkeypatch.setattr(lt_settings, "ai_provider", "none")
    assert lt_settings.ai_mode == "none"


async def test_translates_title_and_excerpt(lt_settings):
    with respx.mock() as m:
        route = m.post("http://translator:5000/translate").mock(return_value=httpx.Response(
            200, json={"translatedText": ["NVIDIA presenta la GPU Rubin", "La empresa mostró su nueva generación."]}))
        async with httpx.AsyncClient() as c:
            r = await ai.LibreTranslateProvider(c).analyze(ai.AIInput(
                "NVIDIA unveils Rubin GPU", "The company showed its new generation.", "X", "en", ""))
    sent = json.loads(route.calls[0].request.content)
    assert sent["source"] == "en" and sent["target"] == "es" and len(sent["q"]) == 2
    assert r.title_es == "NVIDIA presenta la GPU Rubin" and r.summary_es.startswith("La empresa")
    assert r.category is None and r.importance is None  # conserva la clasificación por reglas


async def test_spanish_sources_are_not_translated(lt_settings):
    async with httpx.AsyncClient() as c:
        r = await ai.LibreTranslateProvider(c).analyze(ai.AIInput("Apple lanza el iPhone", "", "Xataka", "es", ""))
    assert r.title_es == "Apple lanza el iPhone" and r.summary_es is None


async def test_unavailable_translator_is_transient(lt_settings):
    with respx.mock() as m:
        m.post("http://translator:5000/translate").mock(side_effect=httpx.ConnectError("down"))
        async with httpx.AsyncClient() as c:
            with pytest.raises(ai.AIError) as exc:
                await ai.LibreTranslateProvider(c).analyze(ai.AIInput("t", "", "X", "en", ""))
    assert exc.value.transient


def test_transient_errors_do_not_consume_attempts():
    from app.models import Article
    from app.services.pipeline import apply_ai_result
    art = Article(ai_attempts=0, ai_status="pending", category="tecnologia", importance=0.4, entities=[])
    apply_ai_result(art, ai.AIError("down", transient=True), ai.LibreTranslateProvider(None))
    assert art.ai_attempts == 0 and art.ai_status == "pending"
    result = ai.AIResult("Título", "Extracto", None, [], None, "unchecked", None, "en")
    apply_ai_result(art, result, ai.LibreTranslateProvider(None))
    assert art.ai_status == "done" and art.ai_model == "libretranslate"
    assert art.category == "tecnologia" and art.importance == 0.4
