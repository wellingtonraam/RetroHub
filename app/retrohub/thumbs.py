"""Capa e screenshots pelo nome do arquivo (correspondência aproximada).

Para cada sistema, o índice de imagens que existem no libretro-thumbnails
(Named_Boxarts / Named_Titles / Named_Snaps) é baixado uma vez pela API do
GitHub (renovado a cada 30 dias) e guardado no SQLite. Para um nome de arquivo
qualquer, escolhemos o nome oficial mais próximo:

1. mesmo título normalizado (sem tags de região/revisão, sem acentos e pontuação,
   artigo "The" no lugar certo): "super mario world.smc", "Super Mario World (U) [!].smc"
   e "Super Mario World (USA).sfc" caem todos em "super mario world";
2. se não houver igual, busca aproximada (difflib) só entre nomes que
   compartilham uma palavra rara com o arquivo, para ser rápida no console;
3. entre os candidatos, prefere a mesma região do arquivo (U/USA, E/Europe,
   J/Japan, B/Brazil…), depois USA/World/Europe, evita Beta/Proto/Demo e prefere
   quem tem boxart.

Arcade fica de fora: arquivos de arcade têm nome de romset (sf2.zip), não de jogo.
"""
import difflib
import json
import logging
import re
import threading
import time

from . import net, titles

log = logging.getLogger("retrohub.thumbs")

TREE = "https://api.github.com/repos/libretro-thumbnails/%s/git/trees/master?recursive=1"
REFRESH_DAYS = 30
KINDS = {"Named_Boxarts": 1, "Named_Titles": 2, "Named_Snaps": 4}
_PATH_RE = re.compile(r'"path":\s*"(Named_(?:Boxarts|Titles|Snaps)/(?:[^"\\]|\\.)*?)\.png"')

SCHEMA = """
CREATE TABLE IF NOT EXISTS thumbs (platform TEXT NOT NULL, name TEXT NOT NULL, norm TEXT NOT NULL,
                                   kinds INTEGER NOT NULL, PRIMARY KEY (platform, name));
CREATE INDEX IF NOT EXISTS idx_thumbs_norm ON thumbs(platform, norm);
CREATE TABLE IF NOT EXISTS thumbs_meta (platform TEXT PRIMARY KEY, fetched_at REAL, entries INTEGER);
"""

REGION_KEYS = {
    "u": "usa", "us": "usa", "usa": "usa", "e": "europe", "eu": "europe", "europe": "europe", "j": "japan",
    "jp": "japan", "japan": "japan", "w": "world", "world": "world", "b": "brazil", "br": "brazil",
    "brazil": "brazil", "k": "korea", "korea": "korea", "f": "france", "france": "france", "g": "germany",
    "germany": "germany", "s": "spain", "spain": "spain", "i": "italy", "italy": "italy",
    "a": "australia", "australia": "australia", "ue": "usa,europe", "ju": "japan,usa",
}
DEFAULT_ORDER = ["usa", "world", "europe", "brazil", "japan"]
BAD_TAGS = ("beta", "proto", "demo", "sample", "pirate", "hack", "kiosk", "debug", "unl", "aftermarket")
STOP = {"the", "of", "and", "a", "an", "no", "de", "la", "le", "in", "to", "vs", "2", "3", "4"}
ROMAN = {"ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8", "ix": "9", "x": "10"}


def canon(norm):
    """Título normalizado + algarismos romanos como números (Final Fantasy II == Final Fantasy 2)."""
    return " ".join(ROMAN.get(t, t) for t in norm.split())


def regions_of(name):
    out = []
    for tag in titles.tags(name):
        for part in re.split(r"\s*,\s*", tag.lower()):
            reg = REGION_KEYS.get(part.strip())
            if reg:
                out.extend(reg.split(","))
    return out


class ThumbIndex(object):
    def __init__(self, store):
        self.store = store
        self._mem = {}            # platform -> (by_norm, by_token)
        self._cache = {}          # (platform, título) -> (nome, kinds) | None
        self._lock = threading.Lock()
        with store.conn() as c:
            c.executescript(SCHEMA)

    # ------------------------------------------------------------ índice
    def has(self, platform):
        r = self.store.conn().execute("SELECT fetched_at FROM thumbs_meta WHERE platform = ?", (platform,)).fetchone()
        return bool(r) and time.time() - (r[0] or 0) < REFRESH_DAYS * 86400

    def fetch(self, platform, system_name):
        """Baixa o índice de imagens do sistema (thread de trabalho)."""
        repo = system_name.replace(" ", "_")
        resp = net.get(TREE % repo, timeout=60, max_bytes=48 * 1024 * 1024,
                       headers={"Accept": "application/vnd.github+json"})
        kinds = {}
        # só os caminhos interessam: evita montar o JSON inteiro na memória do console
        for m in _PATH_RE.finditer(resp.text()):
            path = json.loads('"%s"' % m.group(1))
            folder, name = path.split("/", 1)
            kinds[name] = kinds.get(name, 0) | KINDS[folder]
        rows = [(platform, n, titles.normalize(n), k) for n, k in kinds.items()]
        with self.store._write_lock, self.store.conn() as c:
            c.execute("DELETE FROM thumbs WHERE platform = ?", (platform,))
            c.executemany("INSERT OR REPLACE INTO thumbs(platform, name, norm, kinds) VALUES (?,?,?,?)", rows)
            c.execute("INSERT OR REPLACE INTO thumbs_meta(platform, fetched_at, entries) VALUES (?,?,?)",
                      (platform, time.time(), len(rows)))
        with self._lock:
            self._mem.pop(platform, None)
            self._cache = dict((k, v) for k, v in self._cache.items() if k[0] != platform)
        log.info("índice de imagens %s: %d jogos", platform, len(rows))
        return len(rows)

    def _load(self, platform):
        with self._lock:
            mem = self._mem.get(platform)
        if mem is not None:
            return mem
        by_norm, by_token = {}, {}
        for name, norm, kinds in self.store.conn().execute(
                "SELECT name, norm, kinds FROM thumbs WHERE platform = ?", (platform,)):
            norm = canon(norm)
            by_norm.setdefault(norm, []).append((name, kinds))
            for tok in set(norm.split()):
                if tok not in STOP and len(tok) > 1:
                    by_token.setdefault(tok, set()).add(norm)
        mem = (by_norm, by_token)
        with self._lock:
            self._mem[platform] = mem
        return mem

    # ------------------------------------------------------------ correspondência
    def match(self, platform, title):
        """Nome oficial com imagem mais parecido com o título/arquivo. Retorna (nome, kinds) ou None."""
        if not platform or platform == "arcade" or not title:
            return None
        key = (platform, title)
        if key in self._cache:
            return self._cache[key]
        by_norm, by_token = self._load(platform)
        result = None
        if by_norm:
            q = canon(titles.normalize(title))
            cands = by_norm.get(q)
            if not cands and q:
                cands = self._fuzzy(q, by_norm, by_token)
            if cands:
                result = self._best(cands, title)
        self._cache[key] = result
        return result

    @staticmethod
    def _fuzzy(q, by_norm, by_token):
        toks = [t for t in q.split() if t not in STOP and len(t) > 1]
        # palavras raras primeiro: menos candidatos para comparar
        toks.sort(key=lambda t: len(by_token.get(t, ())) or 10 ** 9)
        pool = set()
        for t in toks[:3]:
            pool |= by_token.get(t, set())
            if len(pool) > 400:
                break
        if not pool:
            return None
        qset = set(q.split())
        best, best_score = None, 0.0
        for cand in pool:
            cset = set(cand.split())
            # todas as palavras do arquivo estão no nome oficial (ex.: "zelda a link to the past"
            # dentro de "the legend of zelda a link to the past"), com poucas sobrando
            contained = qset <= cset and len(cset) - len(qset) <= 4
            ratio = difflib.SequenceMatcher(None, q, cand).ratio()
            score = max(ratio, 0.9 - 0.02 * (len(cset) - len(qset)) if contained else 0.0)
            if score > best_score:
                best, best_score = cand, score
        return by_norm[best] if best is not None and best_score >= 0.82 else None

    @staticmethod
    def _best(cands, title):
        want = regions_of(title)
        low_title = title.lower()

        def score(c):
            name, kinds = c
            low = name.lower()
            regs = regions_of(name)
            s = 0
            if want and any(r in regs for r in want):
                s += 100
            for i, r in enumerate(DEFAULT_ORDER):
                if r in regs:
                    s += 20 - i * 3
                    break
            for bad in BAD_TAGS:
                if bad in low and bad not in low_title:
                    s -= 60
            if "(rev" in low:
                s -= 2
            if kinds & 1:
                s += 15
            if kinds & 4:
                s += 3
            return (s, -len(name))
        return max(cands, key=score)
