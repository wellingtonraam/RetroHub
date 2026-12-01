"""Fonte Samba: as ROMs de uma pasta do seu servidor viram itens pesquisáveis.

A plataforma de cada arquivo vem do nome de uma das pastas do caminho
(ex.: "snes", "Game Boy Advance", "Nintendo - Super Nintendo Entertainment System",
"megadrive") ou, se nenhuma bate, da extensão do arquivo. Arquivos sem plataforma
reconhecível são ignorados. O título é o nome do arquivo (padrão No-Intro dá
capa, ano e gênero pelo catálogo libretro).
"""
from ..i18n import _
import os
import time

from .. import smb, titles
from ..platforms import PLATFORMS
from .json_source import ALIASES

STREAMING = True
BATCH = 500
JUNK = (".txt", ".nfo", ".jpg", ".jpeg", ".png", ".pdf", ".xml", ".srm", ".sav", ".state", ".db", ".ini", ".cfg",
        ".dat", ".url", ".md", ".html", ".bak", ".tmp", ".part")
ROM_EXTS = set(e for p in PLATFORMS for e in p.default_extensions) | {".chd", ".cso", ".pbp", ".m3u", ".cue",
                                                                      ".iso", ".nds", ".zip", ".7z"}
# nomes de pasta comuns em coleções que não estão na lista de apelidos
FOLDER_ALIASES = {
    "nintendosuperentertainmentsystem": "snes", "supernintendoentertainmentsystem": "snes",
    "nintendo64": "n64", "segamastersystemmarkiii": "mastersystem", "mastersystemmarkiii": "mastersystem",
    "segamegadrivegenesis": "megadrive", "megadrivegenesis": "megadrive", "sonyplaystation": "psx",
    "sonyplaystationportable": "psp", "nintendogameboy": "gb", "nintendogameboycolor": "gbc",
    "nintendogameboyadvance": "gba", "nintendods": "nds", "nintendoentertainmentsystem": "nes",
    "fbneoarcadegames": "arcade", "mame2003plus": "arcade", "mame2003": "arcade", "fbneo": "arcade",
}


def handles(url):
    return url.startswith("smb://")


def platform_for(relpath):
    parts = relpath.split("/")
    for folder in parts[:-1]:
        key = titles.re.sub(r"[^a-z0-9]+", "", titles.strip_accents(folder).lower())
        # "Nintendo - Game Boy" -> tenta também sem o prefixo do fabricante
        pid = FOLDER_ALIASES.get(key) or ALIASES.get(key)
        if pid:
            return pid
    return titles.platform_from_uri(parts[-1])


def entries_to_items(server, base, entries):
    items, skipped = [], 0
    for e in entries:
        name = e.path.rsplit("/", 1)[-1]
        ext = os.path.splitext(name)[1].lower()
        if name.startswith(".") or ext in JUNK or ext not in ROM_EXTS:
            skipped += 1
            continue
        pid = platform_for(e.path)
        if not pid:
            skipped += 1
            continue
        title = os.path.splitext(name)[0]
        full = "/".join(x for x in (base, e.path) if x)
        items.append({
            "ext_id": e.path,
            "title": title,
            "norm": titles.normalize(title),
            "platform": pid,
            "region": titles.region_of(title),
            "uris": ["smb://%s/%s/%s" % (server.host, server.share_name, smb.urllib.parse.quote(full))],
            "file_size": e.size,
            "size_label": titles.human_size(e.size),
            "upload_date": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(e.mtime)) if e.mtime else None,
            "extra": {"filename": name, "catalog": _("Samba (%s)") % (server.name or server.host)},
        })
    return items, skipped


def is_platform_dir(path):
    return bool(platform_for(path.rstrip("/") + "/x"))


def fetch(src, store, report, full=True, sink=None, registry=None):
    """Lista o servidor em fluxo: as ROMs vão para o banco em lotes enquanto a listagem continua.

    Só entra nas pastas de plataforma (pula filmes, documentos etc. de servidores grandes).
    """
    from . import FetchResult
    from .. import net
    host, share, base = smb.parse_smb_url(src["url"])
    server = registry.for_url(src["url"]) if registry else smb.Server(host=host, share=share)
    report(_("Conectando em //%s/%s…") % (host, share), None)
    transport = smb.transport_for(server)
    res = FetchResult(name=_("Samba: %s") % (server.name or host))
    collected, batch, seen = [], [], set()
    stats = {"files": 0, "skipped": 0}
    last = [time.time()]

    def flush(folder):
        items, skipped = entries_to_items(server, base, batch)
        stats["skipped"] += skipped
        for it in items:
            seen.add(it["ext_id"])
        if sink is not None:
            sink(items)
        else:
            collected.extend(items)
        del batch[:]
        report("%d ROMs · lendo %s" % (len(seen), folder or "raiz"), None)
        last[0] = time.time()

    folder = ""
    try:
        for entry, folder in smb.iter_smart(transport, base, is_platform_dir, check=lambda: report(None)):
            stats["files"] += 1
            batch.append(entry)
            if len(batch) >= BATCH or time.time() - last[0] > 1.5:
                flush(folder)
        flush(folder)
    except smb.SmbError as e:
        raise net.NetError("offline", str(e))
    res.skipped = stats["skipped"]
    if sink is None:
        res.items = collected
        return res
    res.streamed = True
    res.seen = seen
    res.complete = True
    return res
