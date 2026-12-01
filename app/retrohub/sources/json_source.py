"""Fonte JSON no formato do Hydra, com extensões do RetroHub.

Formato aceito:
{
  "name": "Minha fonte",
  "platform": "gba",                      (opcional, padrão para todos os itens)
  "downloads": [
    { "title": "Jogo (World)",            (obrigatório)
      "uris": ["https://.../jogo.zip"],   (obrigatório; também aceita "uri"/"url")
      "fileSize": "512 KB",               (texto como no Hydra, ou número de bytes)
      "uploadDate": "2025-01-01T00:00:00Z",
      "platform": "gba",                  (RetroHub: id, nome ou apelido)
      "hashes": {"crc32": "...", "md5": "...", "sha1": "..."},
      "region": "World", "id": "..." }
  ]
}
"""
from ..i18n import _
import hashlib
import json

from .. import net
from .. import titles
from ..platforms import PLATFORMS

MAX_ITEMS = 200000
STREAMING = True
BATCH = 2000


def _aliases():
    out = {}
    for p in PLATFORMS:
        for key in [p.id, p.short, p.name] + list(p.aliases):
            out[titles.re.sub(r"[^a-z0-9]+", "", titles.strip_accents(key).lower())] = p.id
    out.update({"genesis": "megadrive", "segagenesis": "megadrive", "segamegadrive": "megadrive",
                "playstation": "psx", "ps1": "psx", "psone": "psx", "playstationportable": "psp",
                "nintendo64": "n64", "nintendods": "nds", "supernintendo": "snes",
                "nintendoentertainmentsystem": "nes", "famicom": "nes", "gameboy": "gb",
                "gameboycolor": "gbc", "gameboyadvance": "gba", "segamastersystem": "mastersystem",
                "mame": "arcade", "fbneo": "arcade"})
    return out


ALIASES = _aliases()


def _hash(v):
    if not v:
        return None
    v = str(v).strip().lower()
    return v if all(c in "0123456789abcdef" for c in v) else None


def parse(data, source_url=""):
    """Converte o JSON da fonte em (nome, itens, ignorados)."""
    if not isinstance(data, dict):
        raise ValueError(_("O arquivo não é um objeto JSON de fonte."))
    downloads = data.get("downloads")
    if not isinstance(downloads, list):
        raise ValueError(_("Fonte inválida: falta a lista \"downloads\"."))
    default_platform = titles.platform_from_name(data.get("platform"), ALIASES)
    items, skipped, seen = [], 0, set()
    for d in downloads[:MAX_ITEMS]:
        if not isinstance(d, dict):
            skipped += 1
            continue
        title = str(d.get("title") or "").strip()
        uris = d.get("uris")
        if uris is None:
            uris = [d.get("uri") or d.get("url")]
        if isinstance(uris, str):
            uris = [uris]
        uris = [u.strip() for u in (uris or []) if isinstance(u, str) and u.strip()]
        if not title or not uris:
            skipped += 1
            continue
        platform = (titles.platform_from_name(d.get("platform"), ALIASES) or default_platform
                    or titles.platform_from_uri(uris[0]) or titles.platform_from_uri(title))
        hashes = d.get("hashes") if isinstance(d.get("hashes"), dict) else {}
        size = titles.parse_size(d.get("fileSize", d.get("size")))
        ext_id = str(d.get("id") or hashlib.sha1((title + "|" + uris[0]).encode("utf-8")).hexdigest())
        if ext_id in seen:
            skipped += 1
            continue
        seen.add(ext_id)
        items.append({
            "ext_id": ext_id,
            "title": title,
            "norm": titles.normalize(title),
            "platform": platform,
            "region": d.get("region") or titles.region_of(title),
            "uris": uris,
            "file_size": size,
            "size_label": d.get("fileSize") if isinstance(d.get("fileSize"), str) else titles.human_size(size),
            "upload_date": d.get("uploadDate"),
            "crc32": _hash(hashes.get("crc32") or d.get("crc32")),
            "md5": _hash(hashes.get("md5") or d.get("md5")),
            "sha1": _hash(hashes.get("sha1") or d.get("sha1")),
            "extra": dict((k, d[k]) for k in ("languages", "description", "version", "developer", "year")
                          if k in d),
        })
    name = data.get("name") if isinstance(data.get("name"), str) else None
    return name, items, skipped


def fetch(src, store, report, full=True, sink=None):
    from . import FetchResult
    report(_("Baixando lista…"), None)
    resp = net.get(src["url"], etag=src.get("etag"), last_modified=src.get("last_modified"))
    if resp.not_modified:
        return FetchResult(not_modified=True)
    report(_("Lendo %d KB…") % (len(resp.body) // 1024), 0.5)
    try:
        data = json.loads(resp.body.decode("utf-8-sig"))
    except ValueError as e:
        raise ValueError(_("JSON inválido: %s") % e)
    name, items, skipped = parse(data, src["url"])
    headers = resp.headers or {}
    if sink is None:
        report(_("%d itens") % len(items), 1.0)
        return FetchResult(items=items, name=name, etag=headers.get("ETag"),
                           last_modified=headers.get("Last-Modified"), skipped=skipped)
    for i in range(0, len(items), BATCH):
        sink(items[i:i + BATCH])
        report(_("%d de %d itens") % (min(i + BATCH, len(items)), len(items)), min(1.0, (i + BATCH) / float(len(items))))
    res = FetchResult(name=name, etag=headers.get("ETag"), last_modified=headers.get("Last-Modified"),
                      skipped=skipped)
    res.streamed = True
    res.seen = set(it["ext_id"] for it in items)
    res.complete = True
    return res
