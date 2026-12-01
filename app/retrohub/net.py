"""Cliente HTTP mínimo sobre urllib (stdlib), sem dependências.

- GET condicional (ETag / Last-Modified) para não baixar o que não mudou.
- Aceita gzip.
- Limite de tamanho para não estourar a RAM do console.
- Erros classificados: offline, http, timeout, tls.
"""
from .i18n import _
import gzip
import io
import logging
import socket
import ssl
import urllib.error
import urllib.request

from . import VERSION

log = logging.getLogger("retrohub.net")

USER_AGENT = "RetroHub/%s (+handheld; ArkOS)" % VERSION
DEFAULT_TIMEOUT = 20
MAX_BYTES = 64 * 1024 * 1024


class NetError(Exception):
    def __init__(self, kind, message, status=None):
        Exception.__init__(self, message)
        self.kind = kind          # offline | http | timeout | tls | too_large | invalid
        self.status = status


class Response(object):
    def __init__(self, status, headers, body, url):
        self.status = status
        self.headers = headers
        self.body = body
        self.url = url

    @property
    def not_modified(self):
        return self.status == 304

    def text(self):
        return self.body.decode("utf-8", "replace")


_ctx = None


def ssl_context():
    global _ctx
    if _ctx is None:
        _ctx = ssl.create_default_context()
    return _ctx


def get(url, etag=None, last_modified=None, timeout=DEFAULT_TIMEOUT, max_bytes=MAX_BYTES, headers=None):
    if url.startswith("file://") or not url.startswith(("http://", "https://")):
        return _get_file(url, max_bytes)
    h = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip", "Accept": "application/json, */*"}
    if etag:
        h["If-None-Match"] = etag
    if last_modified:
        h["If-Modified-Since"] = last_modified
    if headers:
        h.update(headers)
    req = urllib.request.Request(url, headers=h)
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ssl_context())
    except urllib.error.HTTPError as e:
        if e.code == 304:
            return Response(304, e.headers, b"", url)
        raise NetError("http", _("HTTP %d em %s") % (e.code, url), e.code)
    except urllib.error.URLError as e:
        reason = e.reason
        if isinstance(reason, ssl.SSLError):
            raise NetError("tls", _("Falha de TLS: %s") % reason)
        if isinstance(reason, socket.timeout):
            raise NetError("timeout", _("Tempo esgotado"))
        raise NetError("offline", _("Sem conexão: %s") % reason)
    except socket.timeout:
        raise NetError("timeout", _("Tempo esgotado"))
    except ssl.SSLError as e:
        raise NetError("tls", _("Falha de TLS: %s") % e)
    with resp:
        length = resp.headers.get("Content-Length")
        if length and length.isdigit() and int(length) > max_bytes:
            raise NetError("too_large", _("Arquivo grande demais (%s bytes)") % length)
        chunks, total = [], 0
        while True:
            try:
                chunk = resp.read(65536)
            except socket.timeout:
                raise NetError("timeout", _("Tempo esgotado durante a leitura"))
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise NetError("too_large", _("Resposta maior que %d MB") % (max_bytes // (1024 * 1024)))
            chunks.append(chunk)
        body = b"".join(chunks)
        if (resp.headers.get("Content-Encoding") or "").lower() == "gzip":
            try:
                body = gzip.GzipFile(fileobj=io.BytesIO(body)).read()
            except (OSError, EOFError) as e:
                raise NetError("invalid", _("gzip inválido: %s") % e)
        return Response(resp.status, resp.headers, body, resp.geturl())


class Session(object):
    """Conexões HTTP(S) persistentes (keep-alive) para muitas requisições ao mesmo host.

    Evita um handshake TLS por requisição, que é caro na CPU do console.
    Uma Session não deve ser compartilhada entre threads.
    """

    def __init__(self, timeout=DEFAULT_TIMEOUT):
        import http.client
        self._http = http.client
        self.timeout = timeout
        self._conns = {}

    def _conn(self, scheme, host, port):
        key = (scheme, host, port)
        c = self._conns.get(key)
        if c is None:
            if scheme == "https":
                c = self._http.HTTPSConnection(host, port, timeout=self.timeout, context=ssl_context())
            else:
                c = self._http.HTTPConnection(host, port, timeout=self.timeout)
            self._conns[key] = c
        return key, c

    def get(self, url, max_bytes=MAX_BYTES, headers=None):
        import urllib.parse
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https"):
            return get(url, max_bytes=max_bytes, headers=headers)
        path = (p.path or "/") + ("?" + p.query if p.query else "")
        h = {"User-Agent": USER_AGENT, "Accept-Encoding": "gzip", "Accept": "application/json, */*",
             "Connection": "keep-alive"}
        if headers:
            h.update(headers)
        last = None
        for attempt in (1, 2):           # a conexão pode ter sido fechada pelo servidor: reabre uma vez
            key, c = self._conn(p.scheme, p.hostname, p.port)
            try:
                c.request("GET", path, headers=h)
                resp = c.getresponse()
                body = resp.read(max_bytes + 1)
            except (self._http.HTTPException, OSError) as e:
                last = e
                c.close()
                self._conns.pop(key, None)
                continue
            if len(body) > max_bytes:
                raise NetError("too_large", _("Resposta grande demais"))
            if resp.status in (301, 302, 303, 307, 308):
                return get(url, max_bytes=max_bytes, headers=headers)     # redirecionamento: caminho simples
            if resp.status >= 400:
                raise NetError("http", _("HTTP %d em %s") % (resp.status, url), resp.status)
            if (resp.getheader("Content-Encoding") or "").lower() == "gzip":
                body = gzip.GzipFile(fileobj=io.BytesIO(body)).read()
            return Response(resp.status, dict(resp.getheaders()), body, url)
        if isinstance(last, socket.timeout):
            raise NetError("timeout", _("Tempo esgotado"))
        if isinstance(last, ssl.SSLError):
            raise NetError("tls", _("Falha de TLS: %s") % last)
        raise NetError("offline", _("Sem conexão: %s") % last)

    def close(self):
        for c in self._conns.values():
            try:
                c.close()
            except Exception:
                pass
        self._conns.clear()


def head(url, timeout=15):
    """HEAD: retorna (tamanho em bytes ou None, aceita Range?)."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT}, method="HEAD")
    try:
        resp = urllib.request.urlopen(req, timeout=timeout, context=ssl_context())
    except urllib.error.HTTPError as e:
        raise NetError("http", _("HTTP %d em %s") % (e.code, url), e.code)
    except (urllib.error.URLError, socket.timeout, ssl.SSLError) as e:
        raise NetError("offline", _("Sem conexão: %s") % e)
    with resp:
        length = resp.headers.get("Content-Length")
        size = int(length) if length and length.isdigit() else None
        return size, (resp.headers.get("Accept-Ranges") or "").lower() == "bytes"


def _get_file(path, max_bytes):
    if path.startswith("file://"):
        path = path[7:]
    try:
        with open(path, "rb") as f:
            body = f.read(max_bytes + 1)
    except OSError as e:
        raise NetError("offline", _("Não foi possível ler %s: %s") % (path, e.strerror))
    if len(body) > max_bytes:
        raise NetError("too_large", _("Arquivo grande demais"))
    return Response(200, {}, body, path)
