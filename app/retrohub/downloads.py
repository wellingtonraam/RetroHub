"""Gerenciador de downloads.

- Fila persistente no SQLite: sobrevive a fechar o app; ao abrir, os downloads
  interrompidos voltam para a fila e continuam de onde pararam.
- Retomada com HTTP Range (+ If-Range com ETag, para não emendar arquivos
  diferentes). Se o servidor não aceita Range, recomeça do zero.
- Hash (CRC32/MD5/SHA1) calculado durante o download; ao retomar, a parte já
  baixada é lida uma vez para continuar o cálculo. Verificação contra os hashes
  da fonte/resolvedor quando existem.
- Arquivos são baixados para <raiz das ROMs>/.retrohub/downloads (mesma
  partição do destino, pasta oculta que o EmulationStation ignora). A
  instalação na pasta da plataforma é a etapa 6.
- Antes de começar, confere o espaço livre. Thread com prioridade baixa,
  gravação em blocos e um download por vez (configurável).
"""
from .i18n import _
import hashlib
import json
import logging
import os
import re
import shutil
import socket
import ssl
import threading
import time
import urllib.error
import urllib.request
import zlib

from . import installer, net, resolvers, titles

log = logging.getLogger("retrohub.downloads")

CHUNK = 256 * 1024
SAFETY_MARGIN = 32 * 1024 * 1024
RETRY_DELAYS = (2, 5, 10, 20)
ACTIVE = ("queued", "downloading", "verifying", "install_pending", "installing")
MIGRATIONS = ["ALTER TABLE downloads ADD COLUMN installed_paths TEXT",
              "ALTER TABLE downloads ADD COLUMN install_note TEXT"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    item_key TEXT NOT NULL,
    title TEXT NOT NULL,
    platform TEXT,
    source_name TEXT,
    uris TEXT NOT NULL,
    url TEXT,
    filename TEXT,
    staging_dir TEXT NOT NULL,
    dest_dir TEXT,
    part_path TEXT,
    final_path TEXT,
    total INTEGER,
    received INTEGER NOT NULL DEFAULT 0,
    resumable INTEGER,
    etag TEXT,
    exp_crc32 TEXT, exp_md5 TEXT, exp_sha1 TEXT,
    got_crc32 TEXT, got_md5 TEXT, got_sha1 TEXT,
    verified INTEGER,
    error TEXT,
    extra TEXT,
    created_at REAL, updated_at REAL, finished_at REAL
);
CREATE INDEX IF NOT EXISTS idx_downloads_status ON downloads(status);
"""

_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def safe_filename(name, fallback="download"):
    """Nome válido no exFAT/FAT32 (sem caracteres proibidos, sem ponto final, até 180 chars)."""
    name = _BAD_CHARS.sub("_", (name or "").strip()).strip(" .")
    if not name:
        name = fallback
    if len(name) > 180:
        stem, ext = os.path.splitext(name)
        name = stem[:180 - len(ext)] + ext
    return name


def unique_path(directory, filename):
    base, ext = os.path.splitext(filename)
    path = os.path.join(directory, filename)
    n = 2
    while os.path.exists(path):
        path = os.path.join(directory, "%s (%d)%s" % (base, n, ext))
        n += 1
    return path


class _Stop(Exception):
    def __init__(self, kind):
        Exception.__init__(self, kind)
        self.kind = kind          # pause | cancel | shutdown


class Live(object):
    """Progresso em memória (atualizado pela thread, lido pela UI)."""
    __slots__ = ("received", "total", "speed", "phase", "phase_frac")

    def __init__(self, received=0, total=None):
        self.received = received
        self.total = total
        self.speed = 0.0
        self.phase = None         # ex.: "Conferindo parte já baixada"
        self.phase_frac = None

    @property
    def eta(self):
        if self.total and self.speed > 1:
            return max(0, (self.total - self.received) / self.speed)
        return None


class DownloadManager(object):
    def __init__(self, store, env, platforms, wake=None, max_parallel=1, auto_install=lambda: True,
                 on_installed=None, extract_policy=lambda platform: "ask", on_needs_choice=None):
        self.store = store
        self.env = env
        self.platforms = platforms
        self.wake = wake or (lambda: None)
        self.max_parallel = max(1, int(max_parallel))
        self.auto_install = auto_install
        self.on_installed = on_installed or (lambda platform: None)
        self.extract_policy = extract_policy
        self.on_needs_choice = on_needs_choice or (lambda did, title: None)
        self.live = {}
        self._signal = {}
        self._taken = set()
        self._cv = threading.Condition()
        self._stop = False
        with store.conn() as c:
            c.executescript(SCHEMA)
            cols = set(r[1] for r in c.execute("PRAGMA table_info(downloads)"))
            for sql in MIGRATIONS:
                if sql.split("ADD COLUMN ")[1].split()[0] not in cols:
                    c.execute(sql)
            # o que estava em andamento quando o app fechou volta para a fila
            c.execute("UPDATE downloads SET status = 'queued' WHERE status IN ('downloading', 'verifying')")
            c.execute("UPDATE downloads SET status = 'install_pending' WHERE status = 'installing'")
        self._threads = []
        for i in range(self.max_parallel):
            t = threading.Thread(target=self._loop, name="retrohub-dl-%d" % i)
            t.daemon = True
            t.start()
            self._threads.append(t)

    # ------------------------------------------------------------ consultas
    def rows(self):
        return [dict(r) for r in self.store.conn().execute("SELECT * FROM downloads ORDER BY id DESC")]

    def get(self, did):
        r = self.store.conn().execute("SELECT * FROM downloads WHERE id = ?", (did,)).fetchone()
        return dict(r) if r else None

    def for_item(self, item_key):
        r = self.store.conn().execute("SELECT * FROM downloads WHERE item_key = ? ORDER BY id DESC LIMIT 1",
                                      (item_key,)).fetchone()
        return dict(r) if r else None

    def active_count(self):
        return self.store.conn().execute(
            "SELECT COUNT(*) FROM downloads WHERE status IN ('queued','downloading','verifying',"
            "'install_pending','installing')").fetchone()[0]

    def overall_progress(self):
        """(ativos, fração geral ou None) para o indicador da barra superior."""
        got = tot = 0
        n = 0
        for did, lv in list(self.live.items()):
            n += 1
            if lv.total:
                got += lv.received
                tot += lv.total
        q = self.active_count()
        return q, (got / float(tot) if tot else None) if n else None

    # ------------------------------------------------------------ comandos
    def _update(self, did, **fields):
        fields["updated_at"] = time.time()
        keys = sorted(fields)
        with self.store._write_lock, self.store.conn() as c:
            c.execute("UPDATE downloads SET %s WHERE id = ?" % ", ".join("%s = ?" % k for k in keys),
                      [fields[k] for k in keys] + [did])

    def staging_dir_for(self, dest_dir):
        root = None
        nd = os.path.normcase(os.path.abspath(dest_dir))
        for r in self.env.rom_roots:
            nr = os.path.normcase(os.path.abspath(r))
            if nd == nr or nd.startswith(nr + os.sep):
                root = r
                break
        if root is None:
            root = os.path.dirname(os.path.abspath(dest_dir))
        return os.path.join(root, ".retrohub", "downloads")

    def enqueue(self, option, result, cover_urls=None, extract=None):
        """Coloca uma opção de download na fila. Lança ValueError com mensagem para o usuário."""
        item_key = "%s:%s" % (option.source_id, option.ext_id)
        prev = self.for_item(item_key)
        if prev and prev["status"] in ACTIVE:
            raise ValueError(_("Esse download já está na fila."))
        if prev and prev["status"] in ("awaiting_choice", "completed", "conflict", "install_failed") \
                and prev["final_path"] and os.path.exists(prev["final_path"]):
            raise ValueError(_("Já baixado: veja em Downloads para instalar."))
        if prev and prev["status"] == "installed":
            paths = [p for p in json.loads(prev["installed_paths"] or "[]") if os.path.exists(p)]
            if paths:
                raise ValueError(_("Já instalado: %s") % os.path.basename(paths[0]))
        if prev and prev["status"] == "paused":
            self.resume(prev["id"])
            return prev["id"]
        pf = self.platforms.get(result.platform) if result.platform else None
        if pf is None:
            raise ValueError(_("Não sei a plataforma deste jogo; não dá para escolher a pasta."))
        if not pf.exists:
            raise ValueError(_("A pasta de %s não existe (%s). Ajuste em Ajustes → Pastas de ROMs.")
                             % (pf.platform.name, pf.path or _("não encontrada")))
        if not pf.writable:
            raise ValueError(_("A pasta de %s é somente leitura.") % pf.platform.name)
        staging = self.staging_dir_for(pf.path)
        extra = {"cover": cover_urls or [], "filename_hint": option.extra.get("filename"),
                 "extensions": pf.extensions}
        if extract is not None:
            extra["extract"] = bool(extract)
        now = time.time()
        with self.store._write_lock, self.store.conn() as c:
            cur = c.execute(
                "INSERT INTO downloads(status, item_key, title, platform, source_name, uris, staging_dir, dest_dir,"
                " total, exp_crc32, exp_md5, exp_sha1, extra, created_at, updated_at)"
                " VALUES ('queued',?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (item_key, result.title, result.platform, option.source_name, json.dumps(option.uris), staging,
                 pf.path, option.file_size, option.crc32, option.md5, option.sha1,
                 json.dumps(extra, ensure_ascii=False), now, now))
            did = cur.lastrowid
        log.info("download %d na fila: %s (%s)", did, result.title, option.uris[0])
        self._notify()
        return did

    def pause(self, did):
        row = self.get(did)
        if not row:
            return
        if row["status"] in ("downloading", "verifying"):
            self._signal[did] = "pause"
        elif row["status"] == "queued":
            self._update(did, status="paused")
        self.wake()

    def resume(self, did):
        row = self.get(did)
        if row and row["status"] in ("paused", "failed", "canceled"):
            self._update(did, status="queued", error=None)
            self._notify()

    retry = resume

    def cancel(self, did):
        row = self.get(did)
        if not row:
            return
        if row["status"] in ("downloading", "verifying"):
            self._signal[did] = "cancel"
        else:
            self._discard_part(row)
            self._update(did, status="canceled", received=0)
        self.wake()

    def remove(self, did):
        """Remove da lista. Apaga só o arquivo parcial; um download concluído fica no disco."""
        row = self.get(did)
        if not row:
            return
        if row["status"] in ("downloading", "verifying"):
            self._signal[did] = "cancel"
            deadline = time.time() + 3
            while did in self._taken and time.time() < deadline:
                time.sleep(0.05)
        self._discard_part(row)
        with self.store._write_lock, self.store.conn() as c:
            c.execute("DELETE FROM downloads WHERE id = ?", (did,))
        self.live.pop(did, None)

    def clear_finished(self):
        with self.store._write_lock, self.store.conn() as c:
            n = c.execute("DELETE FROM downloads WHERE status IN ('installed','canceled','uninstalled')").rowcount
        return n

    def request_install(self, did, rename=False, extract=None):
        """Instala (ou instala com outro nome) um download concluído, em segundo plano."""
        row = self.get(did)
        if not row or not row["final_path"] or not os.path.exists(row["final_path"]):
            raise ValueError(_("O arquivo baixado não está mais no cartão."))
        extra = json.loads(row["extra"] or "{}")
        extra["rename"] = bool(rename)
        if extract is not None:
            extra["extract"] = bool(extract)
        self._update(did, status="install_pending", error=None, extra=json.dumps(extra, ensure_ascii=False))
        self._notify()

    def discard_file(self, did):
        """Apaga o arquivo baixado (não instalado) e tira da lista."""
        row = self.get(did)
        if row and row["final_path"] and os.path.exists(row["final_path"]):
            os.remove(row["final_path"])
        self.remove(did)

    def uninstall(self, did):
        """Apaga somente os arquivos que o RetroHub instalou para este item."""
        row = self.get(did)
        if not row:
            return 0
        paths = json.loads(row["installed_paths"] or "[]")
        removed = 0
        dirs = set()
        for p in paths:
            if os.path.isfile(p):
                os.remove(p)
                removed += 1
                dirs.add(os.path.dirname(p))
        # subpastas criadas pela instalação que ficaram vazias são removidas
        dest = os.path.normcase(os.path.abspath(row["dest_dir"] or ""))
        for d in sorted(dirs, key=len, reverse=True):
            while d and os.path.normcase(os.path.abspath(d)) != dest and os.path.isdir(d) and not os.listdir(d):
                os.rmdir(d)
                d = os.path.dirname(d)
        self._update(did, status="uninstalled", installed_paths=None)
        if row["platform"]:
            self.on_installed(row["platform"])
        return removed

    def shutdown(self):
        with self._cv:
            self._stop = True
            for did in list(self._taken):
                self._signal[did] = "shutdown"
            self._cv.notify_all()

    def _notify(self):
        with self._cv:
            self._cv.notify_all()
        self.wake()

    @staticmethod
    def _discard_part(row):
        p = row.get("part_path")
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except OSError:
                pass

    # ------------------------------------------------------------ thread
    def _next_job(self):
        q = "SELECT id FROM downloads WHERE status IN ('queued', 'install_pending') ORDER BY id"
        for r in self.store.conn().execute(q):
            if r[0] not in self._taken:
                return r[0]
        return None

    def _loop(self):
        try:
            native = threading.get_native_id() if hasattr(threading, "get_native_id") else None
            if native and hasattr(os, "setpriority"):
                os.setpriority(os.PRIO_PROCESS, native, 10)   # baixa prioridade só desta thread
        except OSError:
            pass
        while True:
            with self._cv:
                did = None
                while not self._stop:
                    did = self._next_job()
                    if did is not None:
                        self._taken.add(did)
                        break
                    self._cv.wait(5)
                if self._stop:
                    return
            try:
                self._run(did)
            except Exception as e:  # noqa: BLE001
                log.exception("download %d", did)
                self._update(did, status="failed", error=_("Erro inesperado: %s") % e)
            finally:
                self._taken.discard(did)
                self._signal.pop(did, None)
                self.live.pop(did, None)
                self.wake()

    def _check(self, did):
        sig = self._signal.get(did)
        if sig:
            raise _Stop(sig)

    def _run(self, did):
        row = self.get(did)
        if row and row["status"] == "install_pending":
            self._install(did)
            return
        if not row or row["status"] != "queued":
            return
        self._update(did, status="downloading", error=None)
        lv = self.live[did] = Live(row["received"] or 0, row["total"])
        self.wake()
        try:
            res = self._resolve(row)
            exp = {"crc32": row["exp_crc32"] or res.hashes.get("crc32"),
                   "md5": row["exp_md5"] or res.hashes.get("md5"),
                   "sha1": row["exp_sha1"] or res.hashes.get("sha1")}
            extra = json.loads(row["extra"] or "{}")
            name = safe_filename(extra.get("filename_hint") or res.filename or row["title"])
            os.makedirs(row["staging_dir"], exist_ok=True)
            part = row["part_path"] or os.path.join(row["staging_dir"], "%d-%s.part" % (did, name))
            self._update(did, url=res.url, filename=name, part_path=part,
                         exp_crc32=exp["crc32"], exp_md5=exp["md5"], exp_sha1=exp["sha1"])
            if res.size and not lv.total:
                lv.total = res.size
            if getattr(res, "smb", None):
                hashes = self._fetch_smb(did, res, part, lv)
            elif res.local:
                hashes = self._copy_local(did, res, part, lv)
            else:
                hashes = self._fetch_http(did, row, res, part, lv)
            self._finish(did, part, name, row["staging_dir"], exp, hashes, lv)
        except _Stop as s:
            if s.kind == "cancel":
                self._discard_part(self.get(did) or {})
                self._update(did, status="canceled", received=0)
                log.info("download %d cancelado", did)
            elif s.kind == "pause":
                self._update(did, status="paused", received=lv.received)
                log.info("download %d pausado em %d bytes", did, lv.received)
            else:   # app fechando: volta para a fila na próxima abertura
                self._update(did, status="queued", received=lv.received)
        except resolvers.Unsupported as e:
            self._update(did, status="failed", error=str(e))
        except net.NetError as e:
            self._update(did, status="failed", error=str(e), received=lv.received)
        except OSError as e:
            self._update(did, status="failed", error=_("Erro de disco: %s") % (e.strerror or e),
                         received=lv.received)

    def _resolve(self, row):
        last = None
        for uri in json.loads(row["uris"]):
            try:
                return resolvers.resolve(uri)
            except (resolvers.Unsupported, net.NetError) as e:
                last = e
        raise last or resolvers.Unsupported(_("Nenhum link utilizável."))

    # ------------------------------------------------------------ transferência
    def _hashers(self):
        return {"sha1": hashlib.sha1(), "md5": hashlib.md5(), "crc32": [0]}

    @staticmethod
    def _feed(h, data):
        h["sha1"].update(data)
        h["md5"].update(data)
        h["crc32"][0] = zlib.crc32(data, h["crc32"][0])

    def _rehash_existing(self, did, part, size, lv):
        h = self._hashers()
        done = 0
        lv.phase = _("Conferindo parte já baixada")
        with open(part, "rb") as f:
            while done < size:
                self._check(did)
                data = f.read(min(CHUNK * 4, size - done))
                if not data:
                    break
                self._feed(h, data)
                done += len(data)
                lv.phase_frac = done / float(size)
        lv.phase = lv.phase_frac = None
        return h, done

    def _check_space(self, staging, need):
        if not need:
            return
        free = shutil.disk_usage(staging).free
        if free < need + SAFETY_MARGIN:
            raise net.NetError("space", _("Espaço insuficiente: faltam %s (livres %s)") % (
                titles.human_size(need + SAFETY_MARGIN - free), titles.human_size(free)))

    def _fetch_http(self, did, row, res, part, lv):
        attempt = 0
        etag = row["etag"]
        while True:
            self._check(did)
            offset = os.path.getsize(part) if os.path.exists(part) else 0
            headers = {"User-Agent": net.USER_AGENT, "Accept-Encoding": "identity"}
            if offset:
                headers["Range"] = "bytes=%d-" % offset
                if etag:
                    headers["If-Range"] = etag
            req = urllib.request.Request(res.url, headers=headers)
            try:
                resp = urllib.request.urlopen(req, timeout=30, context=net.ssl_context())
            except urllib.error.HTTPError as e:
                if e.code == 416 and offset and lv.total and offset >= lv.total:
                    h, __ = self._rehash_existing(did, part, offset, lv)
                    lv.received = offset
                    return h
                if e.code == 416:
                    os.remove(part)
                    continue
                if e.code in (429, 500, 502, 503, 504) and attempt < len(RETRY_DELAYS):
                    self._sleep(did, RETRY_DELAYS[attempt])
                    attempt += 1
                    continue
                raise net.NetError("http", _("O servidor respondeu HTTP %d") % e.code, e.code)
            except (urllib.error.URLError, socket.timeout, ssl.SSLError, ConnectionError) as e:
                if attempt < len(RETRY_DELAYS):
                    log.info("download %d: falha de rede (%s), tentando de novo", did, e)
                    self._sleep(did, RETRY_DELAYS[attempt])
                    attempt += 1
                    continue
                raise net.NetError("offline", _("Sem conexão: %s") % getattr(e, "reason", e))

            with resp:
                status = resp.status
                new_etag = resp.headers.get("ETag")
                accept = (resp.headers.get("Accept-Ranges") or "").lower() == "bytes"
                if status == 206:
                    m = re.match(r"bytes (\d+)-\d+/(\d+|\*)", resp.headers.get("Content-Range") or "")
                    if not m or int(m.group(1)) != offset:
                        # faixa diferente da pedida: não dá para emendar com segurança, recomeça
                        log.info("download %d: Content-Range inesperado, recomeçando", did)
                        os.remove(part)
                        etag = None
                        continue
                    mode = "ab"
                    if m.group(2) != "*":
                        lv.total = int(m.group(2))
                    accept = True
                else:   # 200: o servidor mandou o arquivo inteiro
                    offset = 0
                    mode = "wb"
                    length = resp.headers.get("Content-Length")
                    if length and length.isdigit():
                        lv.total = int(length)
                if new_etag:
                    etag = new_etag
                self._update(did, total=lv.total, resumable=1 if accept else 0, etag=etag)
                if mode == "ab":
                    h, offset = self._rehash_existing(did, part, offset, lv)
                else:
                    h = self._hashers()
                self._check_space(os.path.dirname(part), (lv.total - offset) if lv.total else None)
                lv.received = offset
                try:
                    self._stream(did, resp, part, mode, h, lv)
                except (socket.timeout, ConnectionError, ssl.SSLError, OSError) as e:
                    if isinstance(e, OSError) and e.errno in (28,):   # ENOSPC
                        raise
                    if attempt < len(RETRY_DELAYS) and accept:
                        log.info("download %d: conexão caiu em %d bytes (%s); retomando", did, lv.received, e)
                        self._update(did, received=lv.received)
                        self._sleep(did, RETRY_DELAYS[attempt])
                        attempt += 1
                        continue
                    raise net.NetError("offline", _("A conexão caiu: %s") % e)
                if lv.total and lv.received < lv.total:
                    if attempt < len(RETRY_DELAYS) and accept:
                        attempt += 1
                        continue
                    raise net.NetError("offline", _("Download incompleto (%d de %d bytes)") % (lv.received, lv.total))
                return h

    def _stream(self, did, resp, part, mode, h, lv):
        last_ui = last_db = time.time()
        win_t, win_b = time.time(), lv.received
        with open(part, mode, buffering=1024 * 1024) as f:
            while True:
                self._check(did)
                data = resp.read(CHUNK)
                if not data:
                    break
                f.write(data)
                self._feed(h, data)
                lv.received += len(data)
                now = time.time()
                if now - win_t >= 0.5:
                    inst = (lv.received - win_b) / (now - win_t)
                    lv.speed = inst if lv.speed == 0 else lv.speed * 0.7 + inst * 0.3
                    win_t, win_b = now, lv.received
                if now - last_ui >= 0.25:
                    last_ui = now
                    self.wake()
                if now - last_db >= 3:
                    last_db = now
                    f.flush()
                    self._update(did, received=lv.received)
            f.flush()
            os.fsync(f.fileno())

    def _fetch_smb(self, did, res, part, lv):
        """Copia do servidor Samba, retomando o arquivo parcial; depois calcula os hashes."""
        from . import smb
        server, path = res.smb
        offset = os.path.getsize(part) if os.path.exists(part) else 0
        if lv.total:
            self._check_space(os.path.dirname(part), lv.total - offset)
        self._update(did, resumable=1)
        last = [0.0]

        def progress(n):
            lv.received = n
            now = time.time()
            if now - last[0] >= 0.25:
                dt = now - last[0] if last[0] else 0
                last[0] = now
                self.wake()

        win = {"t": time.time(), "b": offset}

        def progress_speed(n):
            progress(n)
            now = time.time()
            if now - win["t"] >= 0.5:
                inst = (n - win["b"]) / (now - win["t"])
                lv.speed = inst if lv.speed == 0 else lv.speed * 0.7 + inst * 0.3
                win["t"], win["b"] = now, n
        try:
            smb.transport_for(server).get(path, part, lv.total, progress_speed, lambda: self._check(did))
        except smb.SmbError as e:
            raise net.NetError("offline", _("Samba: %s") % e)
        size = os.path.getsize(part)
        lv.total = lv.total or size
        h, __ = self._rehash_existing(did, part, size, lv)
        lv.received = size
        return h

    def _copy_local(self, did, res, part, lv):
        h = self._hashers()
        lv.total = res.size
        self._check_space(os.path.dirname(part), res.size)
        with open(res.url, "rb") as src, open(part, "wb") as dst:
            while True:
                self._check(did)
                data = src.read(CHUNK * 4)
                if not data:
                    break
                dst.write(data)
                self._feed(h, data)
                lv.received += len(data)
                self.wake()
        return h

    def _sleep(self, did, seconds):
        end = time.time() + seconds
        while time.time() < end:
            self._check(did)
            time.sleep(0.2)

    def _finish(self, did, part, name, staging, exp, h, lv):
        self._update(did, status="verifying", received=lv.received)
        self.wake()
        got = {"sha1": h["sha1"].hexdigest(), "md5": h["md5"].hexdigest(),
               "crc32": "%08x" % (h["crc32"][0] & 0xFFFFFFFF)}
        checked = [k for k in ("sha1", "md5", "crc32") if exp.get(k)]
        for k in checked:
            if exp[k].lower() != got[k]:
                os.remove(part)
                self._update(did, status="failed", received=0, got_sha1=got["sha1"], got_md5=got["md5"],
                             got_crc32=got["crc32"], verified=0,
                             error=_("Checksum não confere (%s esperado %s, obtido %s). O arquivo foi descartado.")
                                   % (k.upper(), exp[k][:12], got[k][:12]))
                log.warning("download %d: %s não confere", did, k)
                return
        final = unique_path(staging, name)
        os.replace(part, final)
        self._update(did, status="completed", final_path=final, part_path=None, received=lv.received,
                     total=lv.total or lv.received, got_sha1=got["sha1"], got_md5=got["md5"],
                     got_crc32=got["crc32"], verified=1 if checked else None, finished_at=time.time())
        log.info("download %d concluído: %s (%s)", did, final, "verificado " + "/".join(checked) if checked
                 else _("sem checksum para conferir"))
        if self.auto_install():
            self._install(did)

    # ------------------------------------------------------------ instalação
    def _install(self, did):
        row = self.get(did)
        extra = json.loads(row["extra"] or "{}")
        rename = bool(extra.pop("rename", False))
        extract = extra.get("extract")
        if extract is None:
            policy = self.extract_policy(row["platform"])
            extract = {"extract": True, "keep": False}.get(policy)
        self._update(did, status="installing", error=None, extra=json.dumps(extra, ensure_ascii=False))
        lv = self.live.get(did) or Live(row["received"], row["total"])
        self.live[did] = lv
        lv.phase, lv.phase_frac = _("Instalando"), None
        self.wake()
        try:
            paths, note, already = installer.install(
                row["final_path"], row["filename"] or os.path.basename(row["final_path"]), row["title"],
                row["platform"], self.platforms, row["staging_dir"], rename=rename,
                check=lambda: self._check(did), extract=extract)
        except installer.NeedsChoice as e:
            extra["archive"] = {"kind": e.kind, "accepts": e.accepts_archive}
            self._update(did, status="awaiting_choice", error=None, extra=json.dumps(extra, ensure_ascii=False))
            log.info("download %d: aguardando escolha (extrair ou manter .%s)", did, e.kind)
            self.on_needs_choice(did, row["title"])
            return
        except installer.Conflict as e:
            self._update(did, status="conflict", error=str(e))
            log.info("download %d: conflito %s", did, e.paths)
            return
        except installer.InstallError as e:
            self._update(did, status="install_failed", error=str(e))
            log.warning("download %d: instalação falhou: %s", did, e)
            return
        except _Stop:
            self._update(did, status="completed")
            return
        finally:
            lv.phase = None
        # o arquivo baixado não é mais necessário (foi movido ou extraído)
        if row["final_path"] and os.path.exists(row["final_path"]):
            try:
                os.remove(row["final_path"])
            except OSError:
                pass
        self._update(did, status="installed", installed_paths=json.dumps(paths, ensure_ascii=False),
                     install_note=note, final_path=None, finished_at=time.time())
        log.info("download %d instalado: %s %s", did, paths, note)
        self.on_installed(row["platform"])
