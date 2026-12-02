"""Seguridad del backend: cabeceras HTTP, validación de entradas y protección del panel de administración."""
import hmac
import re
import unicodedata
from urllib.parse import urlsplit

from fastapi import HTTPException, Request

from app.config import get_settings
from app.redis_client import get_redis

# ----------------------------------------------------------------------------- cabeceras HTTP
# La API solo devuelve JSON/SSE: su CSP prohíbe cargar o ejecutar cualquier cosa.
API_SECURITY_HEADERS = {
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Cache-Control": "no-store",
}
# La documentación interactiva (/api/docs) carga Swagger UI desde un CDN: CSP específica para esa página.
DOCS_CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; img-src 'self' data: https://fastapi.tiangolo.com; "
            "frame-ancestors 'none'")


def apply_security_headers(path: str, headers) -> None:
    for name, value in API_SECURITY_HEADERS.items():
        if name == "Cache-Control" and name in headers:
            continue  # respeta cachés explícitas (p. ej. SSE)
        headers[name] = value
    if path.startswith("/api/docs"):
        headers["Content-Security-Policy"] = DOCS_CSP
    if path.startswith("/api/v1/admin"):
        headers["X-Robots-Tag"] = "noindex, nofollow, noarchive"


# ----------------------------------------------------------------------------- limpieza de texto y URLs
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f​-‏  ‪-‮⁦-⁩]")
_TAGS = re.compile(r"<[^>]*>")


def clean_text(value: str | None, max_length: int = 200) -> str:
    """Texto de usuario o de fuentes externas: sin caracteres de control/invisibles ni etiquetas HTML."""
    if not value:
        return ""
    value = unicodedata.normalize("NFC", value)
    value = _CONTROL.sub(" ", value)
    value = _TAGS.sub("", value)
    return re.sub(r"\s+", " ", value).strip()[:max_length]


def safe_http_url(value: str | None) -> str | None:
    """Solo URLs absolutas http(s) con dominio. Descarta javascript:, data:, vbscript:, rutas relativas, etc."""
    if not value or not isinstance(value, str):
        return None
    value = value.strip()
    if any(c in value for c in "\x00\r\n\t <>\"'`"):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        return None
    return value[:2048]


SOURCE_KEY_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
DOMAIN_RE = re.compile(r"^[a-z0-9.-]{1,160}$", re.I)
VERSION_RE = r"^\d{1,4}\.\d{1,4}\.\d{1,4}$"


# ----------------------------------------------------------------------------- panel de administración
MAX_FAILED_ATTEMPTS = 10
LOCKOUT_SECONDS = 15 * 60


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def verify_admin(request: Request) -> None:
    """Clave del panel con comparación en tiempo constante y bloqueo tras 10 intentos fallidos (15 min por IP)."""
    expected = get_settings().admin_token
    if not expected:
        raise HTTPException(503, "El panel no está configurado (falta ADMIN_TOKEN en .env)")
    r = get_redis()
    key = f"nodo:admin:fails:{_client_ip(request)}"
    fails = int(await r.get(key) or 0)
    if fails >= MAX_FAILED_ATTEMPTS:
        raise HTTPException(429, "Demasiados intentos fallidos. Inténtalo de nuevo en unos minutos.")
    provided = request.headers.get("x-admin-token", "")
    if not (len(provided) <= 256 and hmac.compare_digest(provided.encode(), expected.encode())):
        await r.incr(key)
        await r.expire(key, LOCKOUT_SECONDS)
        raise HTTPException(401, "No autorizado")
    if fails:
        await r.delete(key)
