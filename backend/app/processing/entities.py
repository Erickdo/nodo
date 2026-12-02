"""Extracción de entidades por diccionario (siempre disponible, sin IA).

La IA amplía estas entidades cuando está activa; el diccionario garantiza consistencia
en los nombres (p. ej. 'Google Gemini' y 'Gemini' se agrupan bajo 'Gemini').
"""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class EntityDef:
    name: str
    type: str  # empresa | producto | persona | tecnologia | organizacion
    weight: float  # peso de relevancia mediática (0-1)
    aliases: tuple[str, ...] = ()
    case_sensitive: bool = False


ENTITIES: list[EntityDef] = [
    # IA
    EntityDef("OpenAI", "empresa", 1.0),
    EntityDef("ChatGPT", "producto", 0.9),
    EntityDef("Anthropic", "empresa", 0.95),
    EntityDef("Claude", "producto", 0.85, ("Claude AI",), case_sensitive=True),
    EntityDef("Gemini", "producto", 0.85, ("Google Gemini",), case_sensitive=True),
    EntityDef("Google DeepMind", "organizacion", 0.85, ("DeepMind",)),
    EntityDef("Meta AI", "producto", 0.7, ("Llama",), case_sensitive=True),
    EntityDef("Mistral AI", "empresa", 0.7, ("Mistral",), case_sensitive=True),
    EntityDef("DeepSeek", "empresa", 0.8),
    EntityDef("xAI", "empresa", 0.75, ("Grok",), case_sensitive=True),
    EntityDef("Perplexity", "empresa", 0.65),
    EntityDef("Hugging Face", "empresa", 0.6),
    EntityDef("Copilot", "producto", 0.7, ("GitHub Copilot", "Microsoft Copilot"), case_sensitive=True),
    # Big Tech
    EntityDef("Apple", "empresa", 1.0, case_sensitive=True),
    EntityDef("Google", "empresa", 1.0, ("Alphabet",), case_sensitive=True),
    EntityDef("Microsoft", "empresa", 1.0),
    EntityDef("Meta", "empresa", 0.95, ("Facebook", "Instagram", "WhatsApp"), case_sensitive=True),
    EntityDef("Amazon", "empresa", 0.95, ("AWS", "Amazon Web Services"), case_sensitive=True),
    EntityDef("NVIDIA", "empresa", 1.0, ("Nvidia",)),
    EntityDef("Samsung", "empresa", 0.85),
    EntityDef("Tesla", "empresa", 0.85),
    EntityDef("Intel", "empresa", 0.8, case_sensitive=True),
    EntityDef("AMD", "empresa", 0.8, case_sensitive=True),
    EntityDef("TSMC", "empresa", 0.85, case_sensitive=True),
    EntityDef("Qualcomm", "empresa", 0.7),
    EntityDef("Arm", "empresa", 0.6, ("Arm Holdings",), case_sensitive=True),
    EntityDef("Huawei", "empresa", 0.75),
    EntityDef("Xiaomi", "empresa", 0.65),
    EntityDef("Sony", "empresa", 0.7, case_sensitive=True),
    EntityDef("IBM", "empresa", 0.65, case_sensitive=True),
    EntityDef("Oracle", "empresa", 0.65, case_sensitive=True),
    EntityDef("Salesforce", "empresa", 0.6),
    EntityDef("Netflix", "empresa", 0.65),
    EntityDef("TikTok", "producto", 0.8, ("ByteDance",)),
    EntityDef("X (Twitter)", "empresa", 0.7, ("Twitter", "X Corp"), case_sensitive=True),
    EntityDef("Uber", "empresa", 0.55, case_sensitive=True),
    EntityDef("Spotify", "empresa", 0.55),
    # Productos / plataformas
    EntityDef("iPhone", "producto", 0.85, case_sensitive=True),
    EntityDef("iOS", "producto", 0.75, case_sensitive=True),
    EntityDef("macOS", "producto", 0.6, case_sensitive=True),
    EntityDef("Android", "producto", 0.75, case_sensitive=True),
    EntityDef("Windows", "producto", 0.75, case_sensitive=True),
    EntityDef("Linux", "producto", 0.6, case_sensitive=True),
    EntityDef("Pixel", "producto", 0.6, case_sensitive=True),
    EntityDef("Galaxy", "producto", 0.6, case_sensitive=True),
    EntityDef("PlayStation", "producto", 0.7, ("PS5",)),
    EntityDef("Xbox", "producto", 0.7),
    EntityDef("Nintendo", "empresa", 0.75, ("Switch 2",)),
    EntityDef("Steam", "producto", 0.55, ("Valve",), case_sensitive=True),
    EntityDef("Vision Pro", "producto", 0.6),
    # Espacio / ciencia
    EntityDef("SpaceX", "empresa", 0.9),
    EntityDef("Starlink", "producto", 0.75),
    EntityDef("NASA", "organizacion", 0.9, case_sensitive=True),
    EntityDef("Blue Origin", "empresa", 0.65),
    EntityDef("ESA", "organizacion", 0.6, case_sensitive=True),
    # Personas
    EntityDef("Sam Altman", "persona", 0.85, ("Altman",), case_sensitive=True),
    EntityDef("Elon Musk", "persona", 0.85, ("Musk",), case_sensitive=True),
    EntityDef("Tim Cook", "persona", 0.7),
    EntityDef("Sundar Pichai", "persona", 0.7, ("Pichai",)),
    EntityDef("Satya Nadella", "persona", 0.7, ("Nadella",)),
    EntityDef("Jensen Huang", "persona", 0.75),
    EntityDef("Mark Zuckerberg", "persona", 0.75, ("Zuckerberg",)),
    EntityDef("Dario Amodei", "persona", 0.7, ("Amodei",)),
    EntityDef("Demis Hassabis", "persona", 0.65),
    # Tecnologías / temas
    EntityDef("Ransomware", "tecnologia", 0.7),
    EntityDef("Zero-day", "tecnologia", 0.75, ("zero day", "0-day")),
    EntityDef("5G", "tecnologia", 0.55, case_sensitive=True),
    EntityDef("6G", "tecnologia", 0.6, case_sensitive=True),
    EntityDef("Bitcoin", "tecnologia", 0.75, ("BTC",)),
    EntityDef("Ethereum", "tecnologia", 0.65),
    EntityDef("Stablecoins", "tecnologia", 0.55, ("stablecoin",)),
    EntityDef("Quantum computing", "tecnologia", 0.65, ("quantum computer", "computación cuántica", "quantum chip")),
    EntityDef("Semiconductores", "tecnologia", 0.6, ("semiconductor", "semiconductors", "chipmaker", "chipmakers")),
    EntityDef("Humanoid robots", "tecnologia", 0.6, ("humanoid", "humanoide")),
    EntityDef("Drones", "tecnologia", 0.5, ("drone",)),
    EntityDef("Unión Europea", "organizacion", 0.65, ("European Union", "EU Commission", "European Commission",
                                                      "Comisión Europea")),
    EntityDef("FTC", "organizacion", 0.6, case_sensitive=True),
]


def _compile(ed: EntityDef) -> re.Pattern:
    names = sorted({ed.name, *ed.aliases}, key=len, reverse=True)
    alt = "|".join(re.escape(n) for n in names)
    flags = 0 if ed.case_sensitive else re.IGNORECASE
    # Límites de palabra que admiten guiones y números (p. ej. "5G", "Zero-day").
    return re.compile(rf"(?<![\w-])(?:{alt})(?:'s)?(?![\w-])", flags)


_PATTERNS = [(ed, _compile(ed)) for ed in ENTITIES]
ENTITY_WEIGHTS = {ed.name: ed.weight for ed in ENTITIES}


def extract_entities(text: str) -> list[dict]:
    found: dict[str, dict] = {}
    for ed, pattern in _PATTERNS:
        if pattern.search(text):
            found[ed.name] = {"name": ed.name, "type": ed.type}
    # "Google Gemini" no debe contar además como "Google" si solo aparece como parte de él
    return list(found.values())


def merge_entities(*lists: list[dict], limit: int = 12) -> list[dict]:
    seen: dict[str, dict] = {}
    for lst in lists:
        for e in lst or []:
            name = (e.get("name") or "").strip()
            if name and name.lower() not in {k.lower() for k in seen}:
                seen[name] = {"name": name, "type": e.get("type", "tecnologia")}
    return list(seen.values())[:limit]


def entity_weight(name: str) -> float:
    return ENTITY_WEIGHTS.get(name, 0.4)
