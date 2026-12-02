"""Normalización de URLs, textos y fechas."""
import hashlib
import html
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from dateutil import parser as dateparser

TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "utm_id", "utm_name",
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "ref_src", "cmpid", "taid", "guccounter",
    "guce_referrer", "guce_referrer_sig", "ncid", "sr_share", "smid", "src", "via", "__twitter_impression",
}

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_IMG_RE = re.compile(r"<img[^>]+src=[\"']([^\"']+)[\"']", re.I)


def canonicalize_url(url: str) -> str:
    """Quita parámetros de seguimiento, fragmento, 'www.' y barra final para detectar duplicados exactos."""
    url = (url or "").strip()
    parts = urlsplit(url)
    scheme = "https" if parts.scheme in ("http", "https", "") else parts.scheme
    netloc = parts.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    netloc = netloc.removesuffix(":443").removesuffix(":80")
    query = urlencode(
        sorted((k, v) for k, v in parse_qsl(parts.query, keep_blank_values=False)
               if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_"))
    )
    path = parts.path or "/"
    if len(path) > 1:
        path = path.rstrip("/")
    return urlunsplit((scheme, netloc, path, query, ""))


def url_hash(url: str) -> int:
    """Hash estable de 63 bits (cabe en BIGINT con signo)."""
    return int.from_bytes(hashlib.sha256(url.encode()).digest()[:8], "big") >> 1


def domain_of(url: str) -> str:
    netloc = urlsplit(url).netloc.lower()
    return netloc[4:] if netloc.startswith("www.") else netloc


def strip_html(text: str | None) -> str:
    if not text:
        return ""
    text = _TAG_RE.sub(" ", text)
    text = html.unescape(text)
    return _WS_RE.sub(" ", text).strip()


def truncate_words(text: str, max_chars: int = 400) -> str:
    """Extracto corto (no reproducimos artículos de terceros)."""
    if len(text) <= max_chars:
        return text
    cut = text[:max_chars].rsplit(" ", 1)[0]
    return cut.rstrip(",;:.- ") + "…"


def first_image_in_html(text: str | None) -> str | None:
    if not text:
        return None
    m = _IMG_RE.search(text)
    return m.group(1) if m and m.group(1).startswith("http") else None


def parse_datetime(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, (int, float)):
        dt = datetime.fromtimestamp(value, tz=timezone.utc)
    else:
        try:
            dt = dateparser.parse(str(value))
        except (ValueError, OverflowError):
            return None
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def clean_title(title: str, publisher: str | None = None) -> str:
    """Limpia títulos; en agregadores tipo Google News elimina el sufijo ' - Medio'."""
    title = strip_html(title)
    if publisher:
        for sep in (" - ", " | ", " — "):
            suffix = f"{sep}{publisher}"
            if title.endswith(suffix):
                title = title[: -len(suffix)]
    return title.strip()
