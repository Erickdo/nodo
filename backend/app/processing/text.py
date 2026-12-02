"""Tokenización ligera para deduplicación (inglés + español)."""
import re
import unicodedata

STOPWORDS = set(
    """
    a an the and or but if of on in at to for from by with without about as into over after before under
    is are was were be been being has have had do does did will would can could should may might must
    this that these those it its it's they them their there here what which who whom whose when where why how
    new says said report reports reportedly just now more most than then also not no yes all any some via
    vs your you our we us he she his her him i me my up out off down get gets got make makes made
    el la los las un una unos unas y o pero si de del al en a por para con sin sobre como que se su sus
    es son fue ser ha han hay este esta estos estas ese esa eso lo le les mas más ya muy tambien también
    nuevo nueva nuevos nuevas segun según tras ante entre hasta desde cuando donde porque
    """.split()
)

_NON_WORD = re.compile(r"[^a-z0-9$%+.\- ]+")


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _stem(token: str) -> str:
    if len(token) > 4 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return token[:-1]
    return token


def tokenize(text: str) -> list[str]:
    text = _NON_WORD.sub(" ", fold(text).replace("’", "'").replace("'s ", " "))
    tokens = []
    for raw in text.split():
        tok = raw.strip(".-")
        if not tok or tok in STOPWORDS:
            continue
        if len(tok) < 3 and not tok.isdigit() and tok not in {"ai", "ia", "5g", "6g", "x", "os"}:
            continue
        tokens.append(_stem(tok))
    # Orden estable y sin duplicados
    return list(dict.fromkeys(tokens))


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)
