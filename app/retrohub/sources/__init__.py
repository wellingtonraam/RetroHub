"""Fontes de jogos (inspirado no sistema de "download sources" do Hydra).

Uma fonte é identificada por uma URL (ou caminho de arquivo .json no cartão) e
tem um "provider" que sabe ler aquele formato:

- json:          formato do Hydra ({name, downloads:[{title, uris, fileSize, uploadDate}]})
                 e a extensão do RetroHub (platform, hashes, region...).
- homebrewhub:   catálogo do Homebrew Hub (hh.gbdev.io), homebrew livre de GB/GBC/GBA/NES.

Estados: pending (aguardando) · syncing · ok · error · offline · disabled
"""
from ..i18n import _
import logging
import threading
import time

from .. import net
from . import homebrewhub, json_source, smb_source

log = logging.getLogger("retrohub.sources")

PROVIDERS = {
    "json": json_source,
    "homebrewhub": homebrewhub,
    "smb": smb_source,
}

DEFAULT_SOURCES = [
    {"url": homebrewhub.DEFAULT_URL, "kind": "homebrewhub", "name": "Homebrew Hub"},
]

FULL_RESYNC_DAYS = 30


def detect_kind(url):
    for kind, mod in PROVIDERS.items():
        if getattr(mod, "handles", None) and mod.handles(url):
            return kind
    return "json"


class SyncProgress(object):
    """Estado de sincronização compartilhado entre threads (leitura pela UI)."""

    def __init__(self):
        self._lock = threading.Lock()
        self._state = {}

    def set(self, sid, text, fraction=None):
        with self._lock:
            self._state[sid] = (text, fraction)

    def clear(self, sid):
        with self._lock:
            self._state.pop(sid, None)

    def get(self, sid):
        with self._lock:
            return self._state.get(sid)

    def active(self):
        with self._lock:
            return bool(self._state)


class SourceManager(object):
    def __init__(self, store, wake=None):
        self.store = store
        self.wake = wake or (lambda: None)
        self.progress = SyncProgress()
        self._cancel = set()
        self.batches = 0
        self.smb_registry = None   # definido pelo app (servidores Samba salvos)          # aumenta a cada lote gravado (a interface usa para se atualizar)

    # ------------------------------------------------------------ registro
    def ensure_defaults(self):
        """Na primeira execução, registra as fontes padrão (só conteúdo livre)."""
        seeded = self.store.conn().execute("SELECT value FROM meta WHERE key='defaults_seeded'").fetchone()
        if seeded:
            return False
        for d in DEFAULT_SOURCES:
            if not self.store.source_by_url(d["url"]):
                self.store.add_source(d["url"], d["kind"], d["name"], builtin=True)
        with self.store.conn() as c:
            c.execute("INSERT OR REPLACE INTO meta(key, value) VALUES ('defaults_seeded', '1')")
        return True

    def restore_defaults(self):
        added = 0
        for d in DEFAULT_SOURCES:
            if not self.store.source_by_url(d["url"]):
                self.store.add_source(d["url"], d["kind"], d["name"], builtin=True)
                added += 1
        return added

    def add(self, url):
        """Adiciona uma fonte por URL/caminho. Retorna o id. Lança ValueError se inválida/duplicada."""
        url = (url or "").strip()
        if not url:
            raise ValueError(_("Informe uma URL ou arquivo."))
        if " " in url and url.startswith("http"):
            raise ValueError(_("A URL não pode ter espaços."))
        if not (url.startswith(("http://", "https://", "file://", "smb://", "/")) or (len(url) > 2 and url[1] == ":")):
            raise ValueError(_("Use uma URL http(s)://, smb:// ou o caminho de um arquivo .json."))
        if self.store.source_by_url(url):
            raise ValueError(_("Essa fonte já foi adicionada."))
        return self.store.add_source(url, detect_kind(url))

    def remove(self, sid):
        self._cancel.add(sid)
        self.store.remove_source(sid)

    def set_enabled(self, sid, enabled):
        self.store.update_source(sid, enabled=1 if enabled else 0)

    def cancel(self, sid):
        self._cancel.add(sid)

    # ------------------------------------------------------------ sincronização
    def sync(self, sid, force_full=False):
        """Sincroniza uma fonte. Roda em thread de trabalho. Retorna o dict da fonte atualizado."""
        src = self.store.source(sid)
        if not src:
            return None
        provider = PROVIDERS.get(src["kind"])
        if provider is None:
            self.store.update_source(sid, status="error", error=_("Tipo de fonte desconhecido: %s") % src["kind"])
            return self.store.source(sid)
        self._cancel.discard(sid)
        self.store.update_source(sid, status="syncing", error=None)
        self.progress.set(sid, _("Conectando…"), 0.0)
        self.wake()

        def report(text, fraction=None):
            if sid in self._cancel:
                raise _Cancelled()
            if text is None:          # só verificação de cancelamento
                return
            self.progress.set(sid, text, fraction)
            self.wake()

        full = force_full or not src.get("full_synced_at") or \
            (time.time() - (src.get("full_synced_at") or 0)) > FULL_RESYNC_DAYS * 86400
        def sink(items):
            """Grava um lote assim que chega: os jogos aparecem durante a sincronização."""
            if items:
                n = self.store.upsert_items(sid, items)
                self.store.update_source(sid, item_count=n)
                self.batches += 1
                self.wake()

        try:
            if getattr(provider, "STREAMING", False):
                kwargs = {"sink": sink}
                if src["kind"] == "smb":
                    kwargs["registry"] = self.smb_registry
                result = provider.fetch(src, self.store, report, full=full, **kwargs)
            else:
                result = provider.fetch(src, self.store, report, full=full)
            if getattr(result, "streamed", False):
                # itens já gravados por lote; numa sincronização completa, remove o que saiu da fonte
                if getattr(result, "complete", False):
                    removed = self.store.delete_missing(sid, result.seen)
                    if removed:
                        log.info("fonte %s: %d itens que saíram da fonte foram removidos", src["url"], removed)
                count = self.store.conn().execute("SELECT COUNT(*) FROM items WHERE source_id = ?",
                                                  (sid,)).fetchone()[0]
                fields = dict(status="ok", error=None, synced_at=time.time(), item_count=count,
                              skipped_count=result.skipped, etag=result.etag, last_modified=result.last_modified)
                if getattr(result, "complete", False):
                    fields["full_synced_at"] = time.time()
                if result.name and not src.get("name"):
                    fields["name"] = result.name
            elif result.not_modified:
                fields = dict(status="ok", error=None, synced_at=time.time())
            else:
                if result.incremental:
                    count = self.store.upsert_items(sid, result.items)
                else:
                    count = self.store.replace_items(sid, result.items)
                fields = dict(status="ok", error=None, synced_at=time.time(), item_count=count,
                              skipped_count=result.skipped, etag=result.etag,
                              last_modified=result.last_modified)
                if not result.incremental:
                    fields["full_synced_at"] = time.time()
                if result.name and not src.get("name"):
                    fields["name"] = result.name
            self.store.update_source(sid, **fields)
            log.info("fonte %s sincronizada: %s itens (%s)", src["url"], fields.get("item_count", src["item_count"]),
                     "sem mudanças" if result.not_modified else ("incremental" if result.incremental else "completa"))
        except _Cancelled:
            if self.store.source(sid):
                self.store.update_source(sid, status="error", error=_("Sincronização cancelada"))
        except net.NetError as e:
            status = "offline" if e.kind in ("offline", "timeout") else "error"
            self.store.update_source(sid, status=status, error=str(e))
            log.warning("fonte %s: %s", src["url"], e)
        except ValueError as e:
            self.store.update_source(sid, status="error", error=str(e))
            log.warning("fonte %s inválida: %s", src["url"], e)
        except Exception as e:  # noqa: BLE001
            self.store.update_source(sid, status="error", error=_("Erro inesperado: %s") % e)
            log.exception("fonte %s", src["url"])
        finally:
            self.progress.clear(sid)
            self.wake()
        return self.store.source(sid)

    def sync_all(self, only_enabled=True):
        done = []
        for src in self.store.sources():
            if only_enabled and not src["enabled"]:
                continue
            done.append(self.sync(src["id"]))
        return done


class _Cancelled(Exception):
    pass


class FetchResult(object):
    def __init__(self, items=None, name=None, etag=None, last_modified=None, not_modified=False,
                 incremental=False, skipped=0):
        self.items = items or []
        self.name = name
        self.etag = etag
        self.last_modified = last_modified
        self.not_modified = not_modified
        self.incremental = incremental
        self.skipped = skipped
