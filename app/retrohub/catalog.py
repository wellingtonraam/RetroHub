"""Catálogo de metadados e imagens (libretro).

- Metadados: libretro-database/metadat/{releaseyear,genre,developer}/<Sistema>.dat
  (formato clrmamepro, chaveado por CRC32 e nome No-Intro). Baixados por
  plataforma, só para plataformas que têm itens de fontes sem metadados
  próprios, e guardados no SQLite. Renovados a cada 30 dias.
- Imagens: repositórios libretro-thumbnails no GitHub
  (Named_Boxarts, Named_Titles, Named_Snaps), pelo nome No-Intro do item.

URLs verificadas em 2026-11 (thumbnails.libretro.com não serve mais esses caminhos).
"""
from .i18n import _
import logging
import re
import time
import urllib.parse

from . import net, titles

log = logging.getLogger("retrohub.catalog")

LIBRETRO_SYSTEMS = {
    "nes": "Nintendo - Nintendo Entertainment System",
    "snes": "Nintendo - Super Nintendo Entertainment System",
    "gb": "Nintendo - Game Boy",
    "gbc": "Nintendo - Game Boy Color",
    "gba": "Nintendo - Game Boy Advance",
    "nds": "Nintendo - Nintendo DS",
    "n64": "Nintendo - Nintendo 64",
    "megadrive": "Sega - Mega Drive - Genesis",
    "mastersystem": "Sega - Master System - Mark III",
    "psx": "Sony - PlayStation",
    "psp": "Sony - PlayStation Portable",
    "arcade": "FBNeo - Arcade Games",
}
METADAT = "https://raw.githubusercontent.com/libretro/libretro-database/master/metadat/%s/%s.dat"
THUMBS = "https://raw.githubusercontent.com/libretro-thumbnails/%s/master/%s/%s.png"
REFRESH_DAYS = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS catalog (
    platform TEXT NOT NULL, crc TEXT, name TEXT NOT NULL, norm TEXT NOT NULL,
    year TEXT, genre TEXT, developer TEXT
);
CREATE INDEX IF NOT EXISTS idx_catalog_crc ON catalog(platform, crc);
CREATE INDEX IF NOT EXISTS idx_catalog_norm ON catalog(platform, norm);
CREATE TABLE IF NOT EXISTS catalog_meta (platform TEXT PRIMARY KEY, fetched_at REAL, entries INTEGER);
"""

_GAME_RE = re.compile(r"game\s*\((.*?)\n\)", re.S)
_FIELD_RE = re.compile(r'^\s*(comment|name|genre|releaseyear|developer)\s+"(.*)"\s*$', re.M)
_CRC_RE = re.compile(r"crc\s+([0-9A-Fa-f]{8})")


def _latin(text):
    """Remove escritas que a fonte da interface não tem (ex.: japonês) e separadores soltos."""
    if not text:
        return text
    t = re.sub(r"[^\u0000-ɏ‐-‧]+", " ", text)
    t = re.sub(r"\?{2,}", " ", t)            # a base usa "???" para dado desconhecido
    t = re.sub(r"\s*[/,;|-]\s*$", "", re.sub(r"\s+", " ", t)).strip(" /,;|-")
    return t or None


def _thumb_name(title):
    # regra do libretro: &*/:`<>?\| viram "_"
    return re.sub(r'[&*/:`<>?\\|"]', "_", title)


def image_urls(platform, title, kinds=("Named_Boxarts", "Named_Titles", "Named_Snaps")):
    system = LIBRETRO_SYSTEMS.get(platform)
    if not system or not title:
        return []
    repo = system.replace(" ", "_")
    name = urllib.parse.quote(_thumb_name(title))
    return [THUMBS % (repo, kind, name) for kind in kinds]


def parse_dat(text, field):
    """Retorna lista de (crc, nome, valor) para o campo pedido."""
    out = []
    for block in _GAME_RE.findall(text):
        fields = dict(_FIELD_RE.findall(block))
        value = fields.get(field)
        name = fields.get("comment") or fields.get("name")
        m = _CRC_RE.search(block)
        if value and name:
            out.append(((m.group(1).lower() if m else None), name, value))
    return out


class Catalog(object):
    def __init__(self, store):
        from .thumbs import ThumbIndex
        self.store = store
        with store.conn() as c:
            c.executescript(SCHEMA)
        self.thumbs = ThumbIndex(store)

    def needed_thumb_platforms(self):
        """Plataformas com itens sem imagens próprias (precisam do índice de capas por nome)."""
        q = ("SELECT DISTINCT i.platform FROM items i JOIN sources s ON s.id = i.source_id "
             "WHERE s.enabled = 1 AND i.platform IS NOT NULL AND i.platform != 'arcade' "
             "AND (i.extra NOT LIKE '%\"screenshots\"%')")
        return [r[0] for r in self.store.conn().execute(q) if not self.thumbs.has(r[0])]

    def fetch_thumbs(self, platform):
        system = LIBRETRO_SYSTEMS.get(platform)
        return self.thumbs.fetch(platform, system) if system else 0

    def has(self, platform):
        r = self.store.conn().execute("SELECT fetched_at FROM catalog_meta WHERE platform = ?",
                                      (platform,)).fetchone()
        return bool(r) and (time.time() - (r[0] or 0)) < REFRESH_DAYS * 86400

    def needed_platforms(self):
        """Plataformas com itens de fontes que não trazem metadados próprios (sem ano)."""
        q = ("SELECT DISTINCT i.platform FROM items i JOIN sources s ON s.id = i.source_id "
             "WHERE s.enabled = 1 AND i.platform IS NOT NULL AND i.platform != 'arcade' "
             "AND (i.extra NOT LIKE '%\"year\"%')")
        return [r[0] for r in self.store.conn().execute(q) if not self.has(r[0])]

    def fetch(self, platform, report=None):
        """Baixa e indexa os metadados de uma plataforma (thread de trabalho)."""
        system = LIBRETRO_SYSTEMS.get(platform)
        if not system:
            return 0
        merged = {}
        for field, folder in (("releaseyear", "releaseyear"), ("genre", "genre"), ("developer", "developer")):
            if report:
                report(_("Catálogo %s: %s") % (platform.upper(), folder))
            try:
                resp = net.get(METADAT % (folder, urllib.parse.quote(system)), timeout=40,
                               max_bytes=16 * 1024 * 1024)
            except net.NetError as e:
                if e.status == 404:
                    continue
                raise
            for crc, name, value in parse_dat(resp.text(), field):
                key = crc or name
                entry = merged.setdefault(key, {"crc": crc, "name": name})
                entry[{"releaseyear": "year"}.get(field, field)] = value
        rows = [(platform, e["crc"], e["name"], titles.normalize(e["name"]), e.get("year"),
                 _latin(e.get("genre")), _latin(e.get("developer"))) for e in merged.values()]
        with self.store._write_lock, self.store.conn() as c:
            c.execute("DELETE FROM catalog WHERE platform = ?", (platform,))
            c.executemany("INSERT INTO catalog(platform, crc, name, norm, year, genre, developer) "
                          "VALUES (?,?,?,?,?,?,?)", rows)
            c.execute("INSERT OR REPLACE INTO catalog_meta(platform, fetched_at, entries) VALUES (?,?,?)",
                      (platform, time.time(), len(rows)))
        log.info("catálogo %s: %d entradas", platform, len(rows))
        return len(rows)

    def lookup(self, platform, crc=None, norm=None):
        c = self.store.conn()
        if crc:
            r = c.execute("SELECT name, year, genre, developer FROM catalog WHERE platform = ? AND crc = ? LIMIT 1",
                          (platform, crc.lower())).fetchone()
            if r:
                return dict(r)
        if norm:
            r = c.execute("SELECT name, year, genre, developer FROM catalog WHERE platform = ? AND norm = ? "
                          "ORDER BY (year IS NULL), (genre IS NULL) LIMIT 1", (platform, norm)).fetchone()
            if r:
                return dict(r)
        return None

    def enrich(self, results):
        """Completa ano/gênero/desenvolvedor e acha a capa pelo nome (thread de trabalho)."""
        for g in results:
            if not g.extra.get("screenshots") and g.platform and "thumb_name" not in g.extra:
                hit = None
                for o in g.options:
                    hit = self.thumbs.match(g.platform, o.title)
                    if hit:
                        break
                if hit:
                    g.extra["thumb_name"], g.extra["thumb_kinds"] = hit
                    g._covers = None
            if g.extra.get("year") and g.extra.get("genre"):
                continue
            if not g.platform:
                continue
            hit = None
            for o in g.options:
                hit = self.lookup(g.platform, crc=o.crc32, norm=titles.normalize(o.title))
                if hit:
                    break
            if hit:
                for src, dst in (("year", "year"), ("genre", "genre"), ("developer", "developer")):
                    if hit.get(src) and not g.extra.get(dst):
                        g.extra[dst] = hit[src]
                g.extra.setdefault("catalog_name", hit["name"])
        return results


# ------------------------------------------------------------------ imagens de um resultado
KIND_ORDER = [("Named_Boxarts", 1), ("Named_Titles", 2), ("Named_Snaps", 4)]


def _thumb(result, kinds_wanted):
    """URLs libretro: pelo nome encontrado no índice (só os tipos que existem) ou pelo nome exato."""
    name = result.extra.get("thumb_name")
    if name:
        have = result.extra.get("thumb_kinds") or 7
        kinds = [k for k, bit in KIND_ORDER if k in kinds_wanted and have & bit]
        return image_urls(result.platform, name, kinds=tuple(kinds))
    name = result.extra.get("catalog_name") or (result.options[0].title if result.options else result.title)
    return image_urls(result.platform, name, kinds=tuple(kinds_wanted))


def cover_urls(result):
    """Candidatas a capa: capa/screenshot da fonte; senão boxart, tela de título e snap do libretro."""
    shots = result.extra.get("screenshots") or []
    if shots:
        covers = [s for s in shots if "cover" in s.rsplit("/", 1)[-1].lower()]
        return covers[:1] + [s for s in shots if s not in covers][:1]
    return _thumb(result, ("Named_Boxarts", "Named_Titles", "Named_Snaps"))


def gallery_urls(result):
    """Todas as imagens do jogo para o visualizador: capa primeiro, depois screenshots."""
    shots = result.extra.get("screenshots") or []
    if shots:
        covers = [s for s in shots if "cover" in s.rsplit("/", 1)[-1].lower()]
        return covers[:1] + [s for s in shots if s not in covers]
    return [[u] for u in _thumb(result, ("Named_Boxarts", "Named_Titles", "Named_Snaps"))]


def screenshot_urls(result):
    shots = result.extra.get("screenshots") or []
    if shots:
        return [s for s in shots if "cover" not in s.rsplit("/", 1)[-1].lower()] or shots
    return [[u] for u in _thumb(result, ("Named_Titles", "Named_Snaps"))]
