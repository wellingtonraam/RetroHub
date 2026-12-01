"""Normalização de títulos (padrão No-Intro/Redump) e inferência de plataforma."""
import re
import unicodedata

TAG_RE = re.compile(r"\s*[\(\[]([^\)\]]*)[\)\]]")
ARTICLE_RE = re.compile(r"^(.*?),\s*(the|a|an|o|os|as|el|los|las|la|le|les|die|der|das)\b(.*)$")

REGIONS = {
    "usa": "USA", "us": "USA", "u": "USA", "europe": "Europa", "eu": "Europa", "e": "Europa",
    "japan": "Japão", "jp": "Japão", "j": "Japão", "world": "Mundo", "brazil": "Brasil", "br": "Brasil",
    "korea": "Coreia", "france": "França", "germany": "Alemanha", "spain": "Espanha",
    "italy": "Itália", "australia": "Austrália", "asia": "Ásia", "china": "China",
    "usa, europe": "USA/Europa", "japan, usa": "Japão/USA", "usa, brazil": "USA/Brasil",
}

EXT_PLATFORM = {
    ".nes": "nes", ".unf": "nes", ".unif": "nes", ".fds": None,
    ".sfc": "snes", ".smc": "snes", ".fig": "snes", ".swc": "snes",
    ".gb": "gb", ".gbc": "gbc", ".gba": "gba", ".nds": "nds",
    ".z64": "n64", ".n64": "n64", ".v64": "n64",
    ".md": "megadrive", ".gen": "megadrive", ".smd": "megadrive",
    ".sms": "mastersystem", ".cso": "psp",
}


def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def normalize(title):
    """'Legend of Zelda, The - Link's Awakening (USA) (Rev 1)' -> 'the legend of zelda link s awakening'."""
    t = strip_accents(title or "").lower()
    t = TAG_RE.sub(" ", t)
    t = t.strip()
    m = ARTICLE_RE.match(t)
    if m:
        t = "%s %s%s" % (m.group(2), m.group(1), m.group(3))
    t = t.replace("&", " and ")
    t = re.sub(r"[^a-z0-9]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def tags(title):
    return [t.strip() for t in TAG_RE.findall(title or "")]


def region_of(title):
    for tag in tags(title):
        key = tag.lower()
        if key in REGIONS:
            return REGIONS[key]
        parts = [p.strip().lower() for p in key.split(",")]
        if parts and all(p in REGIONS for p in parts):
            return "/".join(REGIONS[p] for p in parts)
    return None


def clean_title(title):
    """Título sem as tags entre parênteses/colchetes."""
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", title or "")).strip()


def platform_from_name(name, aliases):
    """Mapeia um nome livre de plataforma ('Game Boy Advance', 'GBA', 'genesis') para o id interno."""
    if not name:
        return None
    key = re.sub(r"[^a-z0-9]+", "", strip_accents(str(name)).lower())
    return aliases.get(key)


def platform_from_uri(uri):
    path = uri.split("?", 1)[0].split("#", 1)[0].lower()
    for ext, pid in EXT_PLATFORM.items():
        if path.endswith(ext):
            return pid
    return None


def parse_size(value):
    """'6.98 GB' / '512 KB' / 123456 -> bytes (int) ou None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    m = re.match(r"^\s*([\d.,]+)\s*([kmgt]?i?b)?\s*$", str(value), re.I)
    if not m:
        return None
    try:
        num = float(m.group(1).replace(",", "."))
    except ValueError:
        return None
    unit = (m.group(2) or "b").lower().replace("i", "")
    mult = {"b": 1, "kb": 1024, "mb": 1024 ** 2, "gb": 1024 ** 3, "tb": 1024 ** 4}.get(unit, 1)
    return int(num * mult)


def human_size(n):
    if not n:
        return None
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.1f %s" % (n, unit)).replace(".0 ", " ")
        n /= 1024.0
