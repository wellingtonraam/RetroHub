"""Provider do Homebrew Hub (https://hh.gbdev.io), catálogo de homebrew livre
para Game Boy, Game Boy Color, Game Boy Advance e NES.

API verificada em 2026-11:
- GET https://hh3.gbdev.io/api/search?page=N&page_elements=10
  -> {results, page_total, page_current, entries:[...]}, ordenado por firstadded_date desc
- Arquivos: https://hh3.gbdev.io/static/<basepath>/entries/<slug>/<filename>
  (suporta Range e ETag)

Regras de uso respeitadas: ignora entradas com commercial=true, com
use-requirements.disable-downloads e do tipo "hackrom". Requisições são
sequenciais e espaçadas.
"""
from ..i18n import _
import json
import time

from .. import net
from .. import titles

DEFAULT_URL = "https://hh3.gbdev.io/api/search"
STATIC = "https://hh3.gbdev.io/static/%s/entries/%s/%s"
PAGE_SIZE = 10
DELAY = 0.15
PLATFORM_MAP = {"GB": "gb", "GBC": "gbc", "GBA": "gba", "NES": "nes"}
ALLOWED_TYPES = {"game", "demo", "tool", "music", None}
ROM_EXT = (".gb", ".gbc", ".gba", ".nes", ".zip", ".7z", ".sgb", ".cgb")


def handles(url):
    return "hh3.gbdev.io/api" in url or "hh.gbdev.io" in url


def _developer(dev):
    if isinstance(dev, str):
        return dev
    if isinstance(dev, list):
        names = []
        for d in dev:
            if isinstance(d, str):
                names.append(d)
            elif isinstance(d, dict) and d.get("name"):
                names.append(d["name"])
        return ", ".join(names) or None
    if isinstance(dev, dict):
        return dev.get("name")
    return None


def _pick_file(files):
    """Escolhe o arquivo jogável principal (ROM)."""
    if not isinstance(files, list):
        return None
    roms = [f for f in files if isinstance(f, dict) and f.get("filename")
            and f.get("type", "rom") == "rom" and f["filename"].lower().endswith(ROM_EXT)]
    for f in roms:
        if f.get("default"):
            return f
    for f in roms:
        if f.get("playable"):
            return f
    return roms[0] if roms else None


def entry_to_item(e):
    """Converte uma entrada da API em item do RetroHub (ou None se não deve ser listada)."""
    if not isinstance(e, dict) or not e.get("slug"):
        return None
    if e.get("commercial") or e.get("typetag") not in ALLOWED_TYPES:
        return None
    req = e.get("use-requirements") or {}
    if isinstance(req, dict) and req.get("disable-downloads"):
        return None
    platform = PLATFORM_MAP.get(e.get("platform"))
    f = _pick_file(e.get("files"))
    if not platform or not f or not e.get("basepath"):
        return None
    slug, base = e["slug"], e["basepath"]
    title = (e.get("title") or slug).strip()
    hashes = f.get("hash") if isinstance(f.get("hash"), dict) else {}
    shots = [STATIC % (base, slug, s) for s in (e.get("screenshots") or []) if isinstance(s, str)]
    lic = e.get("gameLicense") or e.get("license")
    return {
        "ext_id": slug,
        "title": title,
        "norm": titles.normalize(title),
        "platform": platform,
        "region": None,
        "uris": [STATIC % (base, slug, f["filename"])],
        "file_size": None,
        "size_label": None,
        "upload_date": e.get("firstadded_date"),
        "crc32": None,
        "md5": (hashes.get("md5") or None),
        "sha1": (hashes.get("sha1") or None),
        "extra": {
            "developer": _developer(e.get("developer")),
            "year": str(e.get("date") or "")[:4] or None,
            "description": e.get("description"),
            "typetag": e.get("typetag"),
            "tags": e.get("tags") if isinstance(e.get("tags"), list) else [],
            "license": lic if isinstance(lic, str) else None,
            "assets_license": e.get("assetsLicense") if isinstance(e.get("assetsLicense"), str) else None,
            "screenshots": shots[:8],
            "website": e.get("website") if isinstance(e.get("website"), str) else None,
            "filename": f["filename"].split("/")[-1],
            "catalog": _("Homebrew Hub"),
        },
    }


WORKERS = 4          # páginas buscadas ao mesmo tempo (cada thread com sua conexão keep-alive)
STREAMING = True     # entrega os itens por lote (aparecem na interface durante a sincronização)


def _page_url(url, page):
    sep = "&" if "?" in url else "?"
    return "%s%spage=%d&page_elements=%d" % (url, sep, page, PAGE_SIZE)


def _parse(resp):
    try:
        return json.loads(resp.body.decode("utf-8"))
    except ValueError as e:
        raise ValueError(_("Resposta inválida do Homebrew Hub: %s") % e)


def fetch(src, store, report, full=True, sink=None):
    """Sincroniza o catálogo.

    Completa: página 1 primeiro (descobre o total), depois as demais em paralelo
    (WORKERS threads, conexões persistentes). Cada página convertida é entregue
    a sink(itens) assim que chega, então os jogos aparecem durante a sincronização
    (os mais recentes primeiro, porque a API ordena por data de inclusão).
    Incremental: páginas em sequência até encontrar uma só com itens conhecidos.
    """
    import threading
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from . import FetchResult

    url = src["url"]
    local = threading.local()
    sessions = []
    lock = threading.Lock()

    def session():
        s = getattr(local, "s", None)
        if s is None:
            s = local.s = net.Session(timeout=25)
            with lock:
                sessions.append(s)
        return s

    def get_page(n):
        return n, _parse(session().get(_page_url(url, n)))

    state = {"items": [], "skipped": 0, "seen": set(), "count": 0}

    def consume(data):
        entries = data.get("entries") or []
        batch = []
        for e in entries:
            if isinstance(e, dict) and e.get("slug"):
                state["seen"].add(e["slug"])
            it = entry_to_item(e)
            if it is None:
                state["skipped"] += 1
            else:
                batch.append(it)
        state["count"] += len(batch)
        if sink is not None:
            sink(batch)
        else:
            state["items"].extend(batch)
        return entries

    try:
        __, first = get_page(1)
        total_pages = int(first.get("page_total") or 1)
        total = int(first.get("results") or 0)
        entries = consume(first)
        report(_("Página 1 de %d · %d jogos") % (total_pages, state["count"]), 1.0 / max(1, total_pages))

        if not full:
            page = 1
            while entries and page < total_pages:
                known = store.existing_ext_ids(src["id"], [e.get("slug") for e in entries if isinstance(e, dict)])
                if len(known) >= len([e for e in entries if isinstance(e, dict) and e.get("slug")]):
                    break
                page += 1
                time.sleep(DELAY)
                __, data = get_page(page)
                entries = consume(data)
                report(_("Página %d · %d novos") % (page, state["count"]), None)
            complete = False
        else:
            done = 1
            with ThreadPoolExecutor(max_workers=WORKERS) as ex:
                futures = [ex.submit(get_page, n) for n in range(2, total_pages + 1)]
                try:
                    for fut in as_completed(futures):
                        __, data = fut.result()
                        consume(data)
                        done += 1
                        report(_("Página %d de %d · %d jogos") % (done, total_pages, state["count"]),
                               done / float(max(1, total_pages)))
                except BaseException:
                    for fut in futures:
                        fut.cancel()
                    raise
            got = state["count"] + state["skipped"]
            if total and got < total * 0.9:
                raise ValueError(_("Sincronização incompleta (%d de %d entradas)") % (got, total))
            complete = True
    finally:
        for s in sessions:
            s.close()

    res = FetchResult(items=state["items"], name=_("Homebrew Hub"), incremental=not full, skipped=state["skipped"])
    res.streamed = sink is not None
    res.seen = state["seen"]
    res.complete = complete
    return res
