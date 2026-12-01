"""Resolvedores de link: transformam a URI de uma fonte em uma URL de download direto.

Inspirado nos "hosters" do Hydra: cada resolvedor diz se reconhece a URI e
devolve a URL final (e hashes, quando o serviço informa). Hosts com captcha,
espera obrigatória ou login não são automatizados.
"""
from .i18n import _
import json
import logging
import os
import urllib.parse

from . import net

log = logging.getLogger("retrohub.resolvers")


class Resolved(object):
    def __init__(self, url, filename=None, size=None, hashes=None, local=False):
        self.url = url
        self.filename = filename
        self.size = size
        self.hashes = hashes or {}
        self.local = local


class Unsupported(Exception):
    pass


def _basename(url):
    path = urllib.parse.urlparse(url).path
    return urllib.parse.unquote(path.rsplit("/", 1)[-1]) or None


class ArchiveOrg(object):
    """https://archive.org/download/<id>/<arquivo> ou /details/<id>/<arquivo>.
    Usa a API pública de metadados para obter tamanho e md5/sha1/crc32."""
    name = "archive.org"

    def handles(self, uri):
        host = urllib.parse.urlparse(uri).netloc.lower()
        return host.endswith("archive.org") and ("/download/" in uri or "/details/" in uri)

    def resolve(self, uri):
        p = urllib.parse.urlparse(uri)
        parts = [urllib.parse.unquote(x) for x in p.path.split("/") if x]
        if len(parts) < 3:
            raise Unsupported(_("Link do archive.org sem nome de arquivo."))
        ident, fname = parts[1], "/".join(parts[2:])
        url = "https://archive.org/download/%s/%s" % (urllib.parse.quote(ident), urllib.parse.quote(fname))
        hashes, size = {}, None
        try:
            meta = json.loads(net.get("https://archive.org/metadata/%s" % urllib.parse.quote(ident),
                                      timeout=20).text())
            for f in meta.get("files", []):
                if f.get("name") == fname:
                    size = int(f["size"]) if str(f.get("size", "")).isdigit() else None
                    for k in ("md5", "sha1", "crc32"):
                        if f.get(k):
                            hashes[k] = f[k].lower()
                    break
        except (net.NetError, ValueError) as e:
            log.info("metadados do archive.org indisponíveis: %s", e)
        return Resolved(url, fname.rsplit("/", 1)[-1], size, hashes)


SMB_REGISTRY = None     # definido pelo app


class SmbFile(object):
    """smb://host/share/caminho -> arquivo no servidor Samba (baixado pelo transporte SMB)."""
    name = "samba"

    def handles(self, uri):
        return uri.startswith("smb://")

    def resolve(self, uri):
        from . import smb
        host, share, path = smb.parse_smb_url(uri)
        server = SMB_REGISTRY.for_url(uri) if SMB_REGISTRY else smb.Server(host=host, share=share)
        r = Resolved(uri, path.rsplit("/", 1)[-1])
        r.smb = (server, path)
        return r


class Direct(object):
    name = "direto"

    def handles(self, uri):
        return uri.startswith(("http://", "https://"))

    def resolve(self, uri):
        return Resolved(uri, _basename(uri))


class LocalFile(object):
    name = "arquivo local"

    def handles(self, uri):
        return uri.startswith("file://") or os.path.isabs(uri)

    def resolve(self, uri):
        path = uri[7:] if uri.startswith("file://") else uri
        if not os.path.isfile(path):
            raise Unsupported(_("Arquivo local não encontrado: %s") % path)
        return Resolved(path, os.path.basename(path), os.path.getsize(path), local=True)


RESOLVERS = [SmbFile(), ArchiveOrg(), Direct(), LocalFile()]


def resolve(uri):
    if uri.startswith("magnet:") or uri.lower().endswith(".torrent"):
        raise Unsupported(_("Torrent ainda não é suportado no console."))
    for r in RESOLVERS:
        if r.handles(uri):
            return r.resolve(uri)
    raise Unsupported(_("Tipo de link não suportado: %s") % uri.split(":", 1)[0])
