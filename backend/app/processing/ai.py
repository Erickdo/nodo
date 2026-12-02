"""Capa de IA: titular y resumen originales en español, clasificación, entidades,
importancia y señal de verificación.

Principios (también impuestos en el prompt):
- Solo se usa el texto que la fuente publica en su feed (titular + extracto). Nunca se inventan
  cifras, fechas, declaraciones ni hechos; si el extracto no da detalles, el resumen lo dice.
- El resumen es original y breve; no reproduce el artículo.
- La "verificación" no es un fact-check: marca para revisión humana afirmaciones extraordinarias,
  rumores o lenguaje especulativo, y la portada las penaliza.

El proveedor es intercambiable (interfaz AIProvider). Incluido: Anthropic (API Messages).
"""
import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.categories import CATEGORIES, CATEGORY_SLUGS
from app.config import get_settings


@dataclass
class AIInput:
    title: str
    excerpt: str
    publisher: str
    language: str
    published_at: str


@dataclass
class AIResult:
    title_es: str
    summary_es: str
    category: str | None          # None = conservar la clasificación por reglas
    entities: list[dict]
    importance: float | None      # None = conservar la importancia heurística
    verification_status: str      # ok | review | unchecked
    verification_note: str | None
    language: str


class AIError(Exception):
    def __init__(self, message: str, transient: bool = False):
        super().__init__(message)
        self.transient = transient  # True: el servicio no está disponible; reintentar sin gastar intentos


SYSTEM_PROMPT = f"""Eres el editor de {get_settings().portal_name}, un medio de noticias tecnológicas en español.
Recibes el titular y el extracto que publicó un medio en su feed. Devuelves SOLO un objeto JSON válido.

Reglas estrictas:
1. Usa únicamente la información del titular y el extracto. No añadas cifras, fechas, nombres,
   declaraciones ni hechos que no aparezcan en el texto. No especules.
2. "titulo_es": titular informativo en español (máx. 110 caracteres), fiel al sentido original,
   sin sensacionalismo ni clickbait. Conserva nombres propios y de productos tal cual.
3. "resumen_es": 2-3 frases originales en español (máx. 60 palabras), neutrales. No copies frases
   literales del original. Si el extracto es escaso, resume solo lo que dice el titular.
4. "categoria": exactamente uno de: {", ".join(CATEGORY_SLUGS)}.
   Guía: {"; ".join(f"{c.slug} = {c.description}" for c in CATEGORIES)}
5. "entidades": hasta 8 empresas, productos, personas, organizaciones o tecnologías mencionadas
   explícitamente. Formato {{"nombre": str, "tipo": "empresa|producto|persona|organizacion|tecnologia"}}.
6. "importancia": número 0-1 según impacto para la industria tecnológica global
   (0.9-1 = acontecimiento mayor internacional; 0.6-0.8 = importante para el sector;
   0.3-0.5 = novedad relevante; <0.3 = menor, reseñas, ofertas, contenido patrocinado).
7. "verificacion": {{"estado": "ok" | "revisar", "motivo": str | null}}. Usa "revisar" si el texto
   presenta rumores, filtraciones no confirmadas, afirmaciones extraordinarias sin atribución,
   o lenguaje especulativo ("podría", "se rumorea", "reportedly", "allegedly").
8. "idioma_original": código ISO 639-1 del texto recibido.
"""

USER_TEMPLATE = """Medio: {publisher}
Fecha de publicación: {published_at}
Titular original: {title}
Extracto original: {excerpt}

Responde solo con el JSON."""


class AIProvider(ABC):
    name: str

    @abstractmethod
    async def analyze(self, item: AIInput) -> AIResult: ...


class AnthropicProvider(AIProvider):
    name = "anthropic"

    @property
    def model_name(self) -> str:
        return self.settings.ai_model
    endpoint = "https://api.anthropic.com/v1/messages"

    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.settings = get_settings()

    async def analyze(self, item: AIInput) -> AIResult:
        body = {
            "model": self.settings.ai_model,
            "max_tokens": 700,
            "temperature": 0.2,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": USER_TEMPLATE.format(
                publisher=item.publisher, published_at=item.published_at,
                title=item.title, excerpt=item.excerpt or "(sin extracto)")}],
        }
        headers = {
            "x-api-key": self.settings.anthropic_api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        try:
            resp = await self.client.post(self.endpoint, json=body, headers=headers,
                                          timeout=self.settings.ai_timeout_seconds)
        except httpx.HTTPError as exc:
            raise AIError(f"Error de red IA: {exc}", transient=True) from exc
        if resp.status_code != 200:
            raise AIError(f"IA HTTP {resp.status_code}: {resp.text[:300]}",
                          transient=resp.status_code in (429, 500, 502, 503, 529))
        data = resp.json()
        text = "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
        return parse_ai_json(text, fallback_language=item.language)


_JSON_RE = re.compile(r"\{.*\}", re.S)


def parse_ai_json(text: str, fallback_language: str = "en") -> AIResult:
    match = _JSON_RE.search(text or "")
    if not match:
        raise AIError("La IA no devolvió JSON")
    try:
        obj = json.loads(match.group(0))
    except json.JSONDecodeError as exc:
        raise AIError(f"JSON inválido de la IA: {exc}") from exc

    title = str(obj.get("titulo_es") or "").strip()
    summary = str(obj.get("resumen_es") or "").strip()
    if not title or not summary:
        raise AIError("Respuesta de IA incompleta (titular o resumen vacío)")

    category = str(obj.get("categoria") or "").strip()
    if category not in CATEGORY_SLUGS:
        raise AIError(f"Categoría no válida: {category!r}")

    try:
        importance = float(obj.get("importancia", 0.3))
    except (TypeError, ValueError):
        importance = 0.3
    importance = max(0.0, min(1.0, importance))

    entities = []
    for e in obj.get("entidades") or []:
        if isinstance(e, dict) and e.get("nombre"):
            entities.append({"name": str(e["nombre"]).strip()[:80], "type": str(e.get("tipo") or "tecnologia")})

    ver = obj.get("verificacion") or {}
    status = "review" if str(ver.get("estado", "ok")).lower().startswith("revis") else "ok"
    note = ver.get("motivo") if status == "review" else None

    return AIResult(
        title_es=title[:160],
        summary_es=summary[:700],
        category=category,
        entities=entities[:8],
        importance=round(importance, 3),
        verification_status=status,
        verification_note=(str(note)[:300] if note else None),
        language=str(obj.get("idioma_original") or fallback_language)[:8],
    )


class LibreTranslateProvider(AIProvider):
    """Traductor local y gratuito (LibreTranslate en Docker). Traduce titular y extracto al español.

    No redacta resúmenes ni reclasifica: la categoría, entidades e importancia siguen siendo las de las reglas.
    """
    name = "libretranslate"
    model_name = "libretranslate"

    def __init__(self, client: httpx.AsyncClient):
        self.client = client
        self.settings = get_settings()

    async def analyze(self, item: AIInput) -> AIResult:
        lang = (item.language or "en").lower()[:2]
        texts = [item.title] + ([item.excerpt] if item.excerpt else [])
        if lang == "es":
            translated = texts
        else:
            body = {"q": texts, "source": lang if lang == "en" else "auto", "target": "es", "format": "text"}
            if self.settings.libretranslate_api_key:
                body["api_key"] = self.settings.libretranslate_api_key
            try:
                resp = await self.client.post(f"{self.settings.libretranslate_url.rstrip('/')}/translate",
                                              json=body, timeout=self.settings.ai_timeout_seconds)
            except httpx.HTTPError as exc:
                raise AIError(f"Traductor no disponible: {exc.__class__.__name__}", transient=True) from exc
            if resp.status_code != 200:
                raise AIError(f"Traductor HTTP {resp.status_code}: {resp.text[:200]}",
                              transient=resp.status_code >= 500 or resp.status_code == 429)
            out = resp.json().get("translatedText")
            translated = out if isinstance(out, list) else [out]
            if not translated or not translated[0]:
                raise AIError("El traductor devolvió un texto vacío")
        return AIResult(
            title_es=str(translated[0]).strip()[:300],
            summary_es=(str(translated[1]).strip()[:700] if len(translated) > 1 and translated[1] else None),
            category=None, entities=[], importance=None,
            verification_status="unchecked", verification_note=None, language=lang,
        )


def build_provider(client: httpx.AsyncClient) -> AIProvider | None:
    mode = get_settings().ai_mode
    if mode == "anthropic":
        return AnthropicProvider(client)
    if mode == "libretranslate":
        return LibreTranslateProvider(client)
    return None
