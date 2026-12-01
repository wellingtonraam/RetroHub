"""Pesquisa unificada: consulta todas as fontes ativas e agrupa o mesmo jogo.

Dois itens são o mesmo jogo quando:
1. têm o mesmo hash (sha1, md5 ou crc32) — certeza; ou
2. têm a mesma plataforma e o mesmo título normalizado (sem tags de região/revisão).

Cada grupo vira um resultado com várias "opções" de download (uma por item),
como o Hydra faz quando o mesmo jogo aparece em fontes diferentes.
"""
import json
import re
import time

from . import titles

# tags que descrevem licença, evento ou origem, não gênero
NOT_GENRES = {"opensource", "homebrew", "jamgame", "gamejam", "jam", "freeware", "wip", "demo", "tool",
              "music", "nsfw", "commercial", "physicalrelease", "gbstudio", "gbdk", "asm", "assembly",
              "c", "unofficial", "fangame", "port", "remake", "hackrom", "romhack", "test"}


class Option(object):
    __slots__ = ("id", "source_id", "ext_id", "source_name", "title", "platform", "region", "uris", "file_size",
                 "size_label", "upload_date", "crc32", "md5", "sha1", "extra")

    def __init__(self, row):
        for k in self.__slots__:
            if k not in ("uris", "extra"):
                setattr(self, k, row.get(k))
        self.uris = json.loads(row.get("uris") or "[]")
        try:
            self.extra = json.loads(row.get("extra") or "{}")
        except ValueError:
            self.extra = {}

    @property
    def has_checksum(self):
        return bool(self.sha1 or self.md5 or self.crc32)


class GameResult(object):
    def __init__(self, options):
        # opções mais recentes primeiro
        self.options = sorted(options, key=lambda o: o.upload_date or "", reverse=True)
        best = min(self.options, key=lambda o: (len(titles.tags(o.title)), len(o.title)))
        self.title = titles.clean_title(best.title) or best.title
        self.platform = best.platform
        self.sources = sorted(set(o.source_name or "?" for o in self.options))
        self.extra = {}
        for o in self.options:   # junta metadados (o primeiro que tiver vence)
            for k, v in o.extra.items():
                if v and k not in self.extra:
                    self.extra[k] = v

    @property
    def genres(self):
        """Gêneros/categorias: gênero do catálogo + tags da fonte que parecem gênero."""
        cached = getattr(self, "_genres", None)
        if cached is not None:
            return cached
        out, seen = [], set()
        raw = []
        g = self.extra.get("genre")
        if g:
            raw.extend(x for x in str(g).split("/"))
        raw.extend(t for t in (self.extra.get("tags") or []) if isinstance(t, str))
        for t in raw:
            t = t.strip()
            key = re.sub(r"[^a-z]+", "", t.lower())
            if not key or key in seen or key in NOT_GENRES or ":" in t or re.search(r"\d", t) or len(t) > 24:
                continue
            seen.add(key)
            out.append(t[:1].upper() + t[1:])
        self._genres = out
        return out

    @property
    def size_label(self):
        sizes = [o.size_label or titles.human_size(o.file_size) for o in self.options]
        sizes = [s for s in sizes if s]
        return sizes[0] if sizes else None


def _group(rows):
    parent = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    keys_of = []
    for i, r in enumerate(rows):
        keys = ["n:%s:%s" % (r.get("platform") or "?", r["norm"])]
        for h in ("sha1", "md5", "crc32"):
            if r.get(h):
                keys.append("%s:%s" % (h, r[h]))
        keys_of.append(keys)
        for k in keys:
            union(keys[0], k)
    groups = {}
    order = []
    for i, keys in enumerate(keys_of):
        root = find(keys[0])
        if root not in groups:
            groups[root] = []
            order.append(root)
        groups[root].append(Option(rows[i]))
    return [GameResult(groups[k]) for k in order]


def search(store, query, platform=None, limit=400, order=None, catalog=None):
    """Executa a pesquisa (thread de trabalho). Retorna (resultados, segundos).

    order: None (relevância/recentes), "recent" ou "title".
    """
    t0 = time.time()
    tokens = [t for t in titles.normalize(query).split(" ") if t]
    sql_order = "recent" if (order == "recent" or (order is None and not tokens)) else "norm"
    rows = store.query_items(tokens, platform=platform, limit=limit, order=sql_order)
    results = _group(rows)
    if catalog is not None:
        catalog.enrich(results)
    if order == "title":
        results.sort(key=lambda g: titles.normalize(g.title))
        return results, time.time() - t0
    if tokens and order is None:
        q = " ".join(tokens)
        # relevância simples: título que começa com a busca > contém a palavra inteira > resto
        def rank(g):
            n = titles.normalize(g.title)
            return (0 if n.startswith(q) else (1 if (" " + q + " ") in (" " + n + " ") else 2), n)
        results.sort(key=rank)
    return results, time.time() - t0
