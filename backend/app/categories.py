"""Catálogo de categorías. El slug es estable y se usa en URLs, BD y prompts de IA."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Category:
    slug: str
    name: str
    name_en: str
    description: str


CATEGORIES: list[Category] = [
    Category("inteligencia-artificial", "Inteligencia Artificial", "Artificial Intelligence",
             "OpenAI, Anthropic, Google Gemini, modelos de IA, agentes autónomos y avances en IA."),
    Category("tecnologia", "Tecnología", "Technology",
             "Innovaciones, investigación, avances científicos y nuevos desarrollos."),
    Category("ciberseguridad", "Ciberseguridad", "Cybersecurity",
             "Ciberataques, vulnerabilidades, ransomware y protección de datos."),
    Category("big-tech", "Big Tech", "Big Tech",
             "Apple, Google, Microsoft, Meta, Amazon, NVIDIA, Samsung y otras grandes compañías."),
    Category("gadgets", "Gadgets y Dispositivos", "Gadgets & Devices",
             "Smartphones, computadoras, procesadores, wearables y dispositivos inteligentes."),
    Category("software", "Software y Apps", "Software & Apps",
             "Sistemas operativos, aplicaciones, plataformas y herramientas digitales."),
    Category("startups", "Startups y Negocios", "Startups & Business",
             "Empresas emergentes, inversiones, adquisiciones y movimientos empresariales."),
    Category("robotica", "Robótica", "Robotics",
             "Robótica, automatización, drones y sistemas autónomos."),
    Category("gaming", "Gaming", "Gaming",
             "Videojuegos, consolas, hardware y tecnologías de entretenimiento."),
    Category("espacio-ciencia", "Espacio y Ciencia", "Space & Science",
             "NASA, SpaceX, exploración espacial y ciencia aplicada."),
    Category("telecomunicaciones", "Telecomunicaciones", "Telecommunications",
             "5G, 6G, conectividad, infraestructura y redes."),
    Category("blockchain-fintech", "Blockchain y Fintech", "Blockchain & Fintech",
             "Blockchain, infraestructura financiera, pagos digitales y fintech."),
]

CATEGORY_SLUGS = [c.slug for c in CATEGORIES]
CATEGORY_BY_SLUG = {c.slug: c for c in CATEGORIES}
DEFAULT_CATEGORY = "tecnologia"
