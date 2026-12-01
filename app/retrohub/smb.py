"""Acesso a compartilhamentos Samba (SMB) na rede local.

Dois transportes, mesma interface:
- SmbClient (console/Linux): usa o programa `smbclient`, como o SMBrowser.
  Credenciais vão num arquivo temporário com permissão 600 (-A), nunca na
  linha de comando. Se o servidor recusa o protocolo, tenta de novo com SMB1
  liberado (igual ao SMBrowser).
- Unc (simulador/Windows): caminho de rede \\\\servidor\\compartilhamento, usando
  a sessão do Windows.

Servidores ficam na configuração do RetroHub (config "smb_servers") e podem ser
importados do servers.conf do SMBrowser (nome|servidor|compartilhamento|usuario|dominio|senha).
"""
from .i18n import _
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.parse

log = logging.getLogger("retrohub.smb")

SMBROWSER_CONFS = ["/roms/smbrowser/servers.conf", "/roms2/smbrowser/servers.conf",
                   os.path.expanduser("~/smbrowser/servers.conf")]
PROTO_ERR = re.compile(r"NT_STATUS_CONNECTION_DISCONNECTED|NT_STATUS_INVALID_NETWORK_RESPONSE|"
                       r"protocol negotiation failed|NT_STATUS_NOT_SUPPORTED")
LS_LINE = re.compile(r"^  (.*?)\s+([DAHSRNV]*)\s+(\d+)\s+(\w{3} \w{3}\s+\d+ \d\d:\d\d:\d\d \d{4})\s*$")
EXPLAIN = [
    (("LOGON_FAILURE", "WRONG_PASSWORD", "NO_LOGON_SERVERS", "LOGON_TYPE_NOT_GRANTED"),
     "Usuário ou senha incorretos (ou esse usuário não existe no servidor)."),
    (("ACCOUNT_DISABLED",), "A conta está desativada no servidor."),
    (("ACCOUNT_LOCKED_OUT",), "A conta foi bloqueada (muitas tentativas erradas)."),
    (("ACCESS_DENIED",), "Acesso negado: esse usuário não tem permissão aqui."),
    (("BAD_NETWORK_NAME",), "Esse compartilhamento não existe no servidor (espaços e maiúsculas contam)."),
    (("OBJECT_NAME_NOT_FOUND", "OBJECT_PATH_NOT_FOUND"), "Pasta ou arquivo não encontrado."),
    (("HOST_UNREACHABLE", "CONNECTION_REFUSED", "IO_TIMEOUT", "NETWORK_UNREACHABLE", "Unable to connect"),
     "Não consegui falar com o servidor (confira o IP e o Wi-Fi)."),
    (("protocol negotiation failed", "CONNECTION_DISCONNECTED", "INVALID_NETWORK_RESPONSE"),
     "O servidor recusou a conexão (versão do SMB incompatível)."),
]


class SmbError(Exception):
    pass


def explain(text):
    for keys, msg in EXPLAIN:
        if any(k in text for k in keys):
            return msg
    m = re.search(r"NT_STATUS_[A-Z_0-9]+", text or "")
    return _("Erro SMB: %s") % m.group(0) if m else (text or _("erro desconhecido")).strip().splitlines()[-1][:160]


# ------------------------------------------------------------------ servidores
class Server(object):
    FIELDS = ("id", "name", "host", "share", "user", "domain", "password", "smb1")

    def __init__(self, **kw):
        for f in self.FIELDS:
            setattr(self, f, kw.get(f, "" if f != "smb1" else False))
        self.share = (self.share or "").strip("/\\").replace("\\", "/")
        if not self.id:
            self.id = "%s/%s" % (self.host, self.share)

    @property
    def share_name(self):
        return self.share.split("/", 1)[0]

    @property
    def base_path(self):
        parts = self.share.split("/", 1)
        return parts[1] if len(parts) > 1 else ""

    def url(self, path=""):
        p = "/".join(x for x in (self.share, path.strip("/")) if x)
        return "smb://%s/%s" % (self.host, urllib.parse.quote(p))

    def to_dict(self):
        return dict((f, getattr(self, f)) for f in self.FIELDS)


def parse_smb_url(url):
    """smb://host/share/pasta/arquivo -> (host, share, caminho dentro do share)."""
    p = urllib.parse.urlsplit(url)
    parts = [urllib.parse.unquote(x) for x in p.path.split("/") if x]
    if p.scheme != "smb" or not p.hostname or not parts:
        raise SmbError(_("Endereço Samba inválido: %s") % url)
    return p.hostname, parts[0], "/".join(parts[1:])


def import_smbrowser(paths=None):
    """Lê os servidores salvos no SMBrowser. Retorna lista de Server."""
    out = []
    for path in paths or SMBROWSER_CONFS:
        if not os.path.isfile(path):
            continue
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\r\n")
                if not line or line.startswith("#"):
                    continue
                parts = line.split("|", 5)
                if len(parts) < 3 or not parts[1].strip():
                    continue
                parts += [""] * (6 - len(parts))
                name, host, share, user, dom, pw = [p.strip() if i < 5 else p for i, p in enumerate(parts)]
                out.append(Server(name=name or host, host=host, share=share, user=user, domain=dom,
                                  password=pw.strip()))
        log.info("SMBrowser: %d servidor(es) em %s", len(out), path)
        break
    return out


class Registry(object):
    def __init__(self, config):
        self.config = config

    def all(self):
        return [Server(**d) for d in (self.config.get("smb_servers") or [])]

    def save(self, server):
        items = [s for s in self.all() if s.id != server.id]
        items.append(server)
        self.config.set("smb_servers", [s.to_dict() for s in items])

    def remove(self, sid):
        self.config.set("smb_servers", [s.to_dict() for s in self.all() if s.id != sid])

    def for_url(self, url):
        host, share, path = parse_smb_url(url)
        best = None
        for s in self.all():
            if s.host.lower() == host.lower() and s.share_name.lower() == share.lower():
                if best is None or len(s.share) > len(best.share):
                    best = s
        return best or Server(host=host, share=share)


# ------------------------------------------------------------------ transportes
class Entry(object):
    __slots__ = ("path", "size", "mtime")

    def __init__(self, path, size, mtime):
        self.path, self.size, self.mtime = path, size, mtime


def transport_for(server):
    if os.name == "nt":
        return Unc(server)
    return SmbClient(server)


def smbclient_path():
    return shutil.which("smbclient")


class SmbClient(object):
    def __init__(self, server):
        self.s = server
        self.smb1 = bool(server.smb1)

    def _auth(self):
        if not self.s.user:
            return None
        fd, path = tempfile.mkstemp(prefix="retrohub-smb-", text=True)
        with os.fdopen(fd, "w") as f:
            f.write("username = %s\npassword = %s\n" % (self.s.user, self.s.password))
            if self.s.domain:
                f.write("domain = %s\n" % self.s.domain)
        os.chmod(path, 0o600)
        return path

    def _args(self, auth):
        args = [smbclient_path() or "smbclient", "//%s/%s" % (self.s.host, self.s.share_name)]
        args += ["-A", auth] if auth else ["-N"]
        if self.smb1:
            args += ["--option=client min protocol=NT1", "--option=client max protocol=SMB3"]
        return args

    def run(self, commands, timeout=120):
        if not smbclient_path():
            raise SmbError(_("O programa smbclient não está instalado (o SMBrowser oferece instalar)."))
        auth = self._auth()
        try:
            for attempt in (1, 2):
                p = subprocess.Popen(self._args(auth) + ["-c", commands], stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
                try:
                    out, __ = p.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    p.kill()
                    raise SmbError(_("Tempo esgotado: o servidor não respondeu."))
                text = out.decode("utf-8", "replace")
                if p.returncode != 0 and not self.smb1 and PROTO_ERR.search(text) and attempt == 1:
                    self.smb1 = True
                    continue
                # NO_SUCH_FILE aparece ao listar pastas vazias e não é erro
                if p.returncode != 0 or re.search(r"NT_STATUS_(?!NO_SUCH_FILE)", text):
                    raise SmbError(explain(text))
                return text
        finally:
            if auth:
                os.remove(auth)

    @staticmethod
    def _q(path):
        return '"%s"' % path.replace('"', "")

    def test(self):
        self.run("ls" if not self.s.base_path else "cd %s; ls" % self._q(self.s.base_path), timeout=30)
        return True

    def list(self, base, limit=100000):
        """Lista arquivos recursivamente a partir de base (relativo ao share)."""
        cmd = "recurse ON; prompt OFF; " + ("cd %s; " % self._q(base) if base else "") + "ls"
        text = self.run(cmd, timeout=600)
        return parse_ls(text, base, limit)

    def list_dir(self, path, prefix=""):
        """Arquivos e pastas de um diretório (sem recursão)."""
        text = self.run(("cd %s; " % self._q(path) if path else "") + "ls", timeout=120)
        p = LsParser(path, prefix)
        files, dirs = [], []
        for line in text.splitlines():
            r = p.feed(line)
            if r:
                (dirs if r[0] == "dir" else files).append(r[1])
        return files, dirs

    def iter_recursive(self, path, prefix="", check=None):
        """Lista recursiva em fluxo: cada arquivo sai assim que o smbclient o imprime."""
        if not smbclient_path():
            raise SmbError(_("O programa smbclient não está instalado (o SMBrowser oferece instalar)."))
        auth = self._auth()
        p = None
        try:
            cmd = "recurse ON; prompt OFF; " + ("cd %s; " % self._q(path) if path else "") + "ls"
            p = subprocess.Popen(self._args(auth) + ["-c", cmd], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            parser = LsParser(path, prefix)
            tail = []
            for raw in iter(p.stdout.readline, b""):
                if check:
                    check()
                line = raw.decode("utf-8", "replace")
                r = parser.feed(line)
                if r and r[0] == "file":
                    yield r[1]
                elif "NT_STATUS_" in line and "NO_SUCH_FILE" not in line:
                    tail.append(line)
            p.wait()
            if p.returncode != 0 and tail:
                raise SmbError(explain("".join(tail)))
        finally:
            if p is not None and p.poll() is None:
                p.kill()
            if auth:
                os.remove(auth)

    def get(self, remote, local, size, progress, check):
        """Baixa remote para local, retomando se local já existe (reget). progress(bytes) é chamado."""
        if not smbclient_path():
            raise SmbError(_("O programa smbclient não está instalado."))
        auth = self._auth()
        try:
            cmd = "reget %s %s" % (self._q(remote.replace("/", "\\")), self._q(local))
            p = subprocess.Popen(self._args(auth) + ["-c", cmd], stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            while p.poll() is None:
                try:
                    check()
                except BaseException:
                    p.kill()
                    p.wait()
                    raise
                if os.path.exists(local):
                    progress(os.path.getsize(local))
                time.sleep(0.3)
            out = p.stdout.read().decode("utf-8", "replace")
            if p.returncode != 0 or (size and os.path.exists(local) and os.path.getsize(local) < size):
                raise SmbError(explain(out))
            progress(os.path.getsize(local))
        finally:
            if auth:
                os.remove(auth)


class LsParser(object):
    """Lê a saída de `smbclient ls` linha a linha (permite processar enquanto ainda chega)."""

    def __init__(self, base, prefix=""):
        self.base_parts = [p for p in base.replace("\\", "/").split("/") if p]
        self.prefix = prefix
        self.cur = ""

    def feed(self, line):
        """Retorna ("file"|"dir", Entry) ou None."""
        line = line.rstrip("\r\n")
        if line.startswith("\\"):
            parts = [p for p in line.strip().split("\\") if p]
            # cabeçalho de diretório: caminho a partir da raiz do share
            if parts[:len(self.base_parts)] == self.base_parts:
                parts = parts[len(self.base_parts):]
            self.cur = "/".join(parts)
            return None
        m = LS_LINE.match(line)
        if not m:
            return None
        name, attrs, size, date = m.group(1), m.group(2), int(m.group(3)), m.group(4)
        if name in (".", ".."):
            return None
        try:
            mtime = time.mktime(time.strptime(re.sub(r"\s+", " ", date), "%a %b %d %H:%M:%S %Y"))
        except ValueError:
            mtime = None
        path = "/".join(x for x in (self.prefix, self.cur, name) if x)
        return ("dir" if "D" in attrs else "file"), Entry(path, size, mtime)


def parse_ls(text, base, limit=100000):
    """Interpreta a saída completa de `smbclient -c "recurse ON; ls"` (só arquivos)."""
    p = LsParser(base)
    out = []
    for line in text.splitlines():
        r = p.feed(line)
        if r and r[0] == "file":
            out.append(r[1])
            if len(out) >= limit:
                break
    return out


def iter_smart(transport, base, is_platform_dir, check=None):
    """Lista só onde há jogos, entregando os arquivos à medida que chegam.

    1. Lista a raiz (sem recursão). 2. Se há pastas de plataforma ali (ou um nível
    abaixo, ex.: Nintendo/SNES), lê recursivamente só essas. 3. Senão, lê tudo.
    Retorna um gerador de (Entry, pasta sendo lida).
    """
    files, dirs = transport.list_dir(base)
    for e in files:
        yield e, ""
    targets = [d for d in dirs if is_platform_dir(d.path)]
    if not targets:
        for d in dirs:
            if check:
                check()
            sub_files, sub_dirs = transport.list_dir("/".join(x for x in (base, d.path) if x), prefix=d.path)
            targets += [x for x in sub_dirs if is_platform_dir(x.path)]
    if not targets:
        targets = dirs                      # pasta sem organização por plataforma: lê tudo
    for d in targets:
        for e in transport.iter_recursive("/".join(x for x in (base, d.path) if x), prefix=d.path, check=check):
            yield e, d.path


class Unc(object):
    """Simulador (Windows): o próprio Windows fala SMB pelo caminho \\\\servidor\\share."""

    def __init__(self, server):
        self.s = server

    def _root(self):
        return "\\\\%s\\%s" % (self.s.host, self.s.share_name)

    def _full(self, rel):
        return os.path.join(self._root(), *[p for p in rel.replace("\\", "/").split("/") if p])

    def test(self):
        if not os.path.isdir(self._full(self.s.base_path)):
            raise SmbError(_("Pasta não encontrada ou sem acesso: %s") % self._full(self.s.base_path))
        return True

    def list(self, base, limit=100000):
        root = self._full(base)
        if not os.path.isdir(root):
            raise SmbError(_("Pasta não encontrada ou sem acesso: %s") % root)
        out = []
        for dp, dn, fn in os.walk(root):
            dn[:] = [d for d in dn if not d.startswith(".")]
            for n in fn:
                p = os.path.join(dp, n)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                out.append(Entry(os.path.relpath(p, root).replace("\\", "/"), st.st_size, st.st_mtime))
                if len(out) >= limit:
                    return out
        return out

    def list_dir(self, path, prefix=""):
        root = self._full(path)
        if not os.path.isdir(root):
            raise SmbError(_("Pasta não encontrada ou sem acesso: %s") % root)
        files, dirs = [], []
        for de in os.scandir(root):
            if de.name.startswith("."):
                continue
            try:
                st = de.stat()
            except OSError:
                continue
            e = Entry("/".join(x for x in (prefix, de.name) if x), st.st_size, st.st_mtime)
            (dirs if de.is_dir() else files).append(e)
        return files, dirs

    def iter_recursive(self, path, prefix="", check=None):
        root = self._full(path)
        for dp, dn, fn in os.walk(root):
            if check:
                check()
            dn[:] = [d for d in dn if not d.startswith(".")]
            for n in fn:
                p = os.path.join(dp, n)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                rel = os.path.relpath(p, root).replace("\\", "/")
                yield Entry("/".join(x for x in (prefix, rel) if x), st.st_size, st.st_mtime)

    def get(self, remote, local, size, progress, check):
        src = self._full(remote)
        offset = os.path.getsize(local) if os.path.exists(local) else 0
        with open(src, "rb") as f, open(local, "ab" if offset else "wb") as out:
            f.seek(offset)
            done = offset
            while True:
                check()
                buf = f.read(1024 * 1024)
                if not buf:
                    break
                out.write(buf)
                done += len(buf)
                progress(done)
