"""Clasificación por reglas (base) e importancia heurística.

Se aplica a toda noticia al llegar, para que aparezca clasificada aunque la IA
esté desactivada o caída. Si la IA está activa, su categoría reemplaza a esta.
"""
import math
import re

from app.categories import DEFAULT_CATEGORY
from app.processing.entities import entity_weight
from app.processing.text import fold

# (patrón, peso). Se evalúa sobre título (x3) + extracto.
RULES: dict[str, list[tuple[str, float]]] = {
    "inteligencia-artificial": [
        (r"\b(ai|a\.i\.|ia|artificial intelligence|inteligencia artificial)\b", 2.0),
        (r"\b(llm|large language model|chatbot|genai|generative|generativa|machine learning|deep learning)\b", 2.0),
        (r"\b(openai|chatgpt|anthropic|claude|gemini|deepmind|mistral|deepseek|grok|copilot|llama|perplexity)\b", 2.5),
        (r"\b(agent|agents|agentic|agente|agentes|neural|model weights|reasoning model|gpt-\d)", 1.5),
    ],
    "ciberseguridad": [
        (r"\b(hack|hacked|hacker|hackers|breach|breached|cyberattack|ciberataque|ransomware|malware|phishing)\b", 3.0),
        (r"\b(vulnerability|vulnerabilities|vulnerabilidad|exploit|exploited|zero-day|0-day|cve-\d+|patch|backdoor)\b", 2.5),
        (r"\b(security|seguridad|cybersecurity|ciberseguridad|data leak|filtracion|botnet|ddos|spyware|infostealer)\b", 1.5),
        (r"\b(cisa|fbi|nsa|apt\d*)\b", 1.0),
    ],
    "big-tech": [
        (r"\b(apple|google|alphabet|microsoft|meta|amazon|nvidia|samsung|tesla)\b", 1.5),
        (r"\b(antitrust|antimonopolio|earnings|resultados|layoffs|despidos|ceo|regulators|doj|ftc|lawsuit)\b", 1.0),
    ],
    "gadgets": [
        (r"\b(iphone|ipad|pixel|galaxy|smartphone|phone|telefono|laptop|macbook|tablet|wearable|smartwatch|apple watch)\b", 2.0),
        (r"\b(chip|processor|procesador|cpu|gpu|snapdragon|m\d chip|headphones|earbuds|airpods|camera|display|oled)\b", 1.5),
        (r"\b(review|hands-on|unboxing|análisis|analisis)\b", 1.0),
    ],
    "software": [
        (r"\b(ios|android|windows|macos|linux|app|apps|aplicacion|software|update|actualizacion|browser|chrome|firefox)\b", 1.5),
        (r"\b(open source|codigo abierto|github|developer|developers|desarrolladores|api|sdk|framework|release)\b", 1.5),
    ],
    "startups": [
        (r"\b(startup|startups)\b", 1.0),
        (r"\b(raises|raised|funding|financiacion|series [a-e]|seed round|valuation|valoracion)\b", 2.5),
        (r"\b(acquires|acquisition|adquiere|adquisicion|merger|fusion|ipo|investors|inversores|venture|vc)\b", 2.5),
        (r"\b(revenue|ingresos|unicorn|unicornio)\b", 1.0),
    ],
    "robotica": [
        (r"\b(robot|robots|robotics|robotica|humanoid|humanoide|drone|drones|autonomous|autonomo|automation|automatizacion)\b", 2.5),
        (r"\b(self-driving|waymo|robotaxi|optimus|boston dynamics|figure ai)\b", 2.0),
    ],
    "gaming": [
        (r"\b(game|games|gaming|videojuego|videojuegos|playstation|ps5|xbox|nintendo|switch|steam|esports|gamer)\b", 2.5),
        (r"\b(console|consola|gta|fortnite|epic games|valve|ubisoft|ea|activision)\b", 1.5),
    ],
    "espacio-ciencia": [
        (r"\b(nasa|spacex|starship|rocket|cohete|satellite|satelite|orbit|orbita|moon|luna|mars|marte|esa|blue origin)\b", 2.5),
        (r"\b(space|espacio|astronaut|astronauta|telescope|telescopio|launch|lanzamiento|physics|fisica|quantum)\b", 1.5),
    ],
    "telecomunicaciones": [
        (r"\b(5g|6g|wi-fi|wifi|broadband|fibra|fiber|spectrum|espectro|telecom|carrier|operadora|starlink|satellite internet)\b", 2.5),
        (r"\b(network|connectivity|conectividad|verizon|at&t|t-mobile|vodafone|telefonica|undersea cable)\b", 1.0),
    ],
    "blockchain-fintech": [
        (r"\b(bitcoin|btc|ethereum|crypto|cripto|blockchain|stablecoin|stablecoins|defi|nft|web3|token)\b", 3.0),
        (r"\b(fintech|payments|pagos|paypal|stripe|visa|mastercard|digital wallet|banking|banca)\b", 2.0),
    ],
    "tecnologia": [
        (r"\b(research|researchers|investigacion|investigadores|study|estudio|scientists|cientificos|breakthrough|innovation)\b", 1.5),
    ],
}

_COMPILED = {cat: [(re.compile(p, re.I), w) for p, w in rules] for cat, rules in RULES.items()}

HIGH_IMPACT = re.compile(
    r"\b(breach|hacked|ransomware|zero-day|outage|caida|acquire[sd]?|acquisition|adquiere|merger|antitrust|"
    r"lawsuit|demanda|ban|banned|prohibe|layoffs|despidos|ipo|billion|mil millones|record|launches|lanza|unveils|"
    r"presenta|announces|anuncia|recall|fine[sd]?|multa|shutdown|sanctions|sanciones|export controls|first-ever)\b",
    re.I,
)


def classify(title: str, excerpt: str = "", category_hint: str | None = None) -> str:
    text = fold(f"{title} {title} {title} {excerpt}")
    scores: dict[str, float] = {}
    for cat, rules in _COMPILED.items():
        total = 0.0
        for pattern, weight in rules:
            hits = len(pattern.findall(text))
            if hits:
                total += weight * min(hits, 3)
        if total:
            scores[cat] = total
    if category_hint:
        scores[category_hint] = scores.get(category_hint, 0) + 2.0
    if not scores:
        return category_hint or DEFAULT_CATEGORY
    # Big Tech solo gana si no hay un tema más específico con fuerza similar.
    best = max(scores, key=scores.get)
    if best == "big-tech":
        specific = {k: v for k, v in scores.items() if k not in ("big-tech", "tecnologia")}
        if specific:
            alt = max(specific, key=specific.get)
            if specific[alt] >= scores["big-tech"] * 0.8:
                best = alt
    return best


def heuristic_importance(title: str, excerpt: str, entities: list[dict], signals: dict | None = None,
                         is_official: bool = False) -> float:
    """0-1. Se sustituye por la valoración de la IA cuando está disponible."""
    weights = sorted((entity_weight(e["name"]) for e in entities), reverse=True)
    ent_score = 0.0
    if weights:
        ent_score = weights[0] * 0.7 + (sum(weights[1:3]) / 2 * 0.3 if len(weights) > 1 else 0)
    impact = 0.25 if HIGH_IMPACT.search(fold(f"{title} {excerpt}")) else 0.0
    hn = 0.0
    if signals and signals.get("hn_points"):
        hn = min(0.2, math.log10(max(signals["hn_points"], 1)) / 15)
    official = 0.1 if is_official else 0.0
    return round(min(1.0, 0.15 + ent_score * 0.5 + impact + hn + official), 3)
