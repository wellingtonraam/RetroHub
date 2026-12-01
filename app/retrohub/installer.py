"""Instalação de um arquivo baixado na pasta da plataforma.

Regras:
- O formato é identificado pelos "magic bytes", não só pela extensão
  (zip, 7z, gzip, rar).
- Arcade: o romset fica compactado como veio (os cores leem o .zip/.7z).
- Arquivo que não é compactado: instalado como está, se a extensão é aceita
  pela plataforma (ou por outra plataforma cuja pasta existe, ex.: um .gbc
  vindo de uma lista de Game Boy).
- Compactado com um único jogo: extrai só a ROM (sem leia-me, imagens etc.).
- Compactado com vários arquivos do jogo (ex.: .cue + .bin, .m3u + discos):
  extrai numa subpasta com o nome do jogo.
- Compactado sem nenhum arquivo aceito, mas a plataforma aceita o próprio
  compactado: instala o compactado.
- Nunca sobrescreve: se o destino existe com o mesmo conteúdo, é "já
  instalado"; se o conteúdo é outro, gera um conflito para o usuário decidir
  (instalar com outro nome ou descartar).
- Extração segura: bloqueia caminhos absolutos e "..", confere o espaço livre
  pelo tamanho descompactado, extrai numa pasta temporária na mesma partição e
  só então move (rename atômico) para o destino.
"""
from .i18n import _
import gzip
import hashlib
import logging
import os
import re
import shutil
import subprocess
import zipfile

from . import titles
from .platforms import PLATFORMS

log = logging.getLogger("retrohub.installer")

ARCHIVE_EXTS = (".zip", ".7z", ".gz", ".rar")
JUNK_EXTS = (".txt", ".nfo", ".diz", ".url", ".htm", ".html", ".pdf", ".md", ".jpg", ".jpeg", ".png",
             ".gif", ".bmp", ".ini", ".db", ".sfv", ".exe", ".lnk")
JUNK_NAMES = ("__macosx", ".ds_store", "thumbs.db", "desktop.ini")
SEVEN_ZIP_CANDIDATES = ("7z", "7za", "7zr", "/usr/bin/7z", "/usr/bin/7za", "/opt/7z/7z",
                        r"C:\Program Files\7-Zip\7z.exe")
SAFETY = 16 * 1024 * 1024


class InstallError(Exception):
    pass


class NeedsChoice(Exception):
    """O arquivo é compactado e a política da plataforma é perguntar."""

    def __init__(self, kind, accepts_archive):
        Exception.__init__(self, _("Escolha se o arquivo .%s deve ser extraído ou mantido compactado.") % kind)
        self.kind = kind
        self.accepts_archive = accepts_archive


def kind_from_name(name):
    """Tipo de compactado pela extensão do nome/URL (para perguntar antes de baixar)."""
    low = (name or "").split("?", 1)[0].lower()
    for ext, kind in ((".zip", "zip"), (".7z", "7z"), (".gz", "gz"), (".rar", "rar")):
        if low.endswith(ext):
            return kind
    return None


def accepts(pf, kind):
    return bool(pf) and ("." + kind) in pf.extensions


class Conflict(Exception):
    def __init__(self, paths):
        Exception.__init__(self, _("Já existe arquivo diferente com o mesmo nome: %s") % ", ".join(paths))
        self.paths = paths


# ------------------------------------------------------------------ formatos
def sniff(path):
    with open(path, "rb") as f:
        head = f.read(8)
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06"):
        return "zip"
    if head[:6] == b"7z\xbc\xaf\x27\x1c":
        return "7z"
    if head[:2] == b"\x1f\x8b":
        return "gz"
    if head[:4] == b"Rar!":
        return "rar"
    return None


class _Result(object):
    def __init__(self, returncode, stdout, stderr):
        self.returncode, self.stdout, self.stderr = returncode, stdout, stderr


def _run(args, timeout):
    """subprocess.run compatível com Python 3.4 (o Python do sistema pode ser antigo)."""
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()
        out, err = p.communicate()
        raise InstallError(_("O 7-Zip demorou demais e foi interrompido."))
    return _Result(p.returncode, out, err)


def seven_zip():
    for c in SEVEN_ZIP_CANDIDATES:
        p = shutil.which(c) if not os.path.isabs(c) else (c if os.path.isfile(c) else None)
        if p:
            return p
    return None


def _ext(name):
    return os.path.splitext(name)[1].lower()


def _is_junk(name):
    low = name.replace("\\", "/").lower()
    parts = low.split("/")
    return any(p in JUNK_NAMES or p.startswith("._") for p in parts) or low.endswith(JUNK_EXTS)


def _safe_member(name):
    n = name.replace("\\", "/")
    if n.startswith("/") or re.match(r"^[a-zA-Z]:", n) or ".." in n.split("/"):
        return None
    return n.strip("/")


class Member(object):
    def __init__(self, name, size):
        self.name = name
        self.size = size


def list_members(path, kind):
    if kind == "zip":
        with zipfile.ZipFile(path) as z:
            return [Member(i.filename, i.file_size) for i in z.infolist() if not i.is_dir()]
    if kind == "7z":
        exe = seven_zip()
        if not exe:
            raise InstallError(_("Arquivo .7z, mas o 7-Zip não está instalado no sistema."))
        out = _run([exe, "l", "-slt", "-ba", path], 120).stdout.decode("utf-8", "replace")
        members, cur = [], {}
        for line in out.splitlines() + [""]:
            if not line.strip():
                if cur.get("Path") and cur.get("Folder", "-") != "+" and "D" not in cur.get("Attributes", ""):
                    members.append(Member(cur["Path"], int(cur.get("Size") or 0)))
                cur = {}
                continue
            if " = " in line:
                k, v = line.split(" = ", 1)
                cur[k.strip()] = v.strip()
        return members
    if kind == "gz":
        base = os.path.basename(path)
        inner = base[:-3] if base.lower().endswith(".gz") else base + ".bin"
        return [Member(re.sub(r"^\d+-", "", inner), 0)]
    if kind == "rar":
        raise InstallError(_("Arquivos .rar não são suportados para extração."))
    return []


def extract_members(path, kind, names, out_dir, check=None):
    """Extrai os membros pedidos para out_dir (já validados por _safe_member)."""
    os.makedirs(out_dir, exist_ok=True)
    if kind == "zip":
        with zipfile.ZipFile(path) as z:
            for n in names:
                safe = _safe_member(n)
                target = os.path.join(out_dir, *safe.split("/"))
                os.makedirs(os.path.dirname(target), exist_ok=True)
                with z.open(n) as src, open(target, "wb") as dst:
                    while True:
                        if check:
                            check()
                        buf = src.read(1024 * 1024)
                        if not buf:
                            break
                        dst.write(buf)
        return
    if kind == "7z":
        exe = seven_zip()
        args = [exe, "x", "-y", "-o" + out_dir, path] + list(names)
        r = _run(args, 3600)
        if r.returncode != 0:
            raise InstallError(_("7-Zip falhou: %s") % r.stderr.decode("utf-8", "replace")[-200:])
        return
    if kind == "gz":
        target = os.path.join(out_dir, names[0])
        with gzip.open(path, "rb") as src, open(target, "wb") as dst:
            while True:
                if check:
                    check()
                buf = src.read(1024 * 1024)
                if not buf:
                    break
                dst.write(buf)
        return
    raise InstallError(_("Formato não suportado."))


def sha1_file(path):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for buf in iter(lambda: f.read(1024 * 1024), b""):
            h.update(buf)
    return h.hexdigest()


# ------------------------------------------------------------------ plataforma
def platform_for_ext(ext, preferred, platforms):
    """Plataforma (PlatformFolder) que aceita a extensão: a preferida se aceitar, senão a do mapa de extensões."""
    pf = platforms.get(preferred) if preferred else None
    if pf and ext in pf.extensions:
        return pf
    guess = titles.EXT_PLATFORM.get(ext)
    if guess:
        alt = platforms.get(guess)
        if alt and alt.exists and ext in alt.extensions:
            return alt
    return None


# ------------------------------------------------------------------ plano de instalação
class Plan(object):
    """O que será instalado: lista de (origem relativa ou None, destino absoluto)."""

    def __init__(self, mode, platform_folder, items, note=""):
        self.mode = mode                # "as_is" | "single" | "folder"
        self.pf = platform_folder
        self.items = items              # [(member_name|None, dest_path)]
        self.note = note
        self.folder = None
        self.size = 0


def _clean_folder_name(title, fallback):
    name = titles.clean_title(title) or fallback
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(" .")
    return name[:120] or fallback


def make_plan(file_path, filename, title, platform_id, platforms, extract=None):
    """extract: True = extrair · False = manter compactado · None = perguntar (lança NeedsChoice)."""
    pf = platforms.get(platform_id) if platform_id else None
    kind = sniff(file_path)
    ext = _ext(filename)

    if not kind:
        target = platform_for_ext(ext, platform_id, platforms)
        if target is None:
            accepted = " ".join(pf.extensions) if pf else "—"
            raise InstallError(_("A extensão %s não é aceita por %s (aceita: %s).")
                               % (ext or _("(sem extensão)"), pf.platform.name if pf else _("nenhuma plataforma"),
                                  accepted))
        note = "" if target is pf else _("Instalado em %s (pela extensão %s).") % (target.platform.name, ext)
        return Plan("as_is", target, [(None, os.path.join(target.path, filename))], note), kind

    if pf is None or not pf.exists:
        raise InstallError(_("A pasta da plataforma não existe. Ajuste em Ajustes → Pastas de ROMs."))

    archive_ext = "." + kind if kind != "gz" else ".gz"
    if platform_id == "arcade":
        if archive_ext not in pf.extensions:
            raise InstallError(_("O Arcade desta instalação não aceita %s.") % archive_ext)
        name = filename if _ext(filename) == archive_ext else os.path.splitext(filename)[0] + archive_ext
        return Plan("as_is", pf, [(None, os.path.join(pf.path, name))], _("Romset mantido compactado.")), kind

    accepts_archive = archive_ext in pf.extensions
    if kind == "rar" and not accepts_archive:
        raise InstallError(_("Arquivos .rar não podem ser extraídos aqui e %s não aceita .rar.") % pf.platform.name)
    if extract is None:
        raise NeedsChoice(kind, accepts_archive)
    if extract is False:
        if not accepts_archive:
            raise InstallError(_("%s não aceita arquivos %s: é preciso extrair.") % (pf.platform.name, archive_ext))
        name = filename if _ext(filename) == archive_ext else filename + archive_ext
        return Plan("as_is", pf, [(None, os.path.join(pf.path, name))], _("Mantido compactado (%s).") % archive_ext), kind

    members = [m for m in list_members(file_path, kind) if _safe_member(m.name)]
    useful = [m for m in members if not _is_junk(m.name)]
    if not useful:
        raise InstallError(_("O arquivo compactado não tem nenhum arquivo de jogo (só documentos/imagens)."))
    valid = [m for m in useful if _ext(m.name) in pf.extensions and _ext(m.name) not in ARCHIVE_EXTS]
    if not valid:
        # talvez a ROM seja de outra plataforma (ex.: .gbc numa lista de GB)
        for m in useful:
            alt = platform_for_ext(_ext(m.name), platform_id, platforms)
            if alt and alt is not pf:
                pf = alt
                valid = [x for x in useful if _ext(x.name) in pf.extensions]
                break
    if not valid:
        if archive_ext in pf.extensions:
            return Plan("as_is", pf, [(None, os.path.join(pf.path, filename))],
                        _("A plataforma aceita o arquivo compactado.")), kind
        found = ", ".join(sorted(set(_ext(m.name) or "?" for m in useful))) or "nada"
        raise InstallError(_("Nenhum arquivo aceito por %s dentro do compactado (encontrado: %s).")
                           % (pf.platform.name, found))

    total = sum(m.size for m in useful)
    if len(valid) == 1 and all(m is valid[0] or _ext(m.name) in ARCHIVE_EXTS for m in useful):
        m = valid[0]
        base = _safe_member(m.name).split("/")[-1]
        return _with_size(Plan("single", pf, [(m.name, os.path.join(pf.path, base))]), total), kind

    # vários arquivos: subpasta com o nome do jogo, sem a pasta raiz única do compactado
    names = [_safe_member(m.name) for m in useful]
    roots = set(n.split("/")[0] for n in names)
    strip = len(roots) == 1 and all("/" in n for n in names)
    folder = _clean_folder_name(title, os.path.splitext(filename)[0])
    items = []
    for m, n in zip(useful, names):
        rel = n.split("/", 1)[1] if strip else n
        items.append((m.name, os.path.join(pf.path, folder, *rel.split("/"))))
    plan = Plan("folder", pf, items, _("Vários arquivos: instalados na subpasta “%s”.") % folder)
    plan.folder = os.path.join(pf.path, folder)
    return _with_size(plan, total), kind


def _with_size(plan, size):
    plan.size = size
    return plan


def _renamed(path):
    base, ext = os.path.splitext(path)
    n = 2
    while os.path.exists("%s (%d)%s" % (base, n, ext)):
        n += 1
    return "%s (%d)%s" % (base, n, ext)


def install(file_path, filename, title, platform_id, platforms, work_dir, rename=False, check=None, extract=None):
    """Executa a instalação. Retorna (lista de caminhos instalados, nota, já_instalado)."""
    plan, kind = make_plan(file_path, filename, title, platform_id, platforms, extract=extract)
    if rename:
        if plan.mode == "folder":
            new_folder = _renamed(plan.folder)
            plan.items = [(m, new_folder + d[len(plan.folder):]) for m, d in plan.items]
            plan.note = _("Instalado na subpasta “%s”.") % os.path.basename(new_folder)
        else:
            plan.items = [(m, _renamed(d) if os.path.exists(d) else d) for m, d in plan.items]

    # espaço livre (descompactado) na partição de destino
    need = getattr(plan, "size", 0) or (os.path.getsize(file_path) if plan.mode == "as_is" else 0)
    free = shutil.disk_usage(plan.pf.path).free
    if plan.mode != "as_is" and need + SAFETY > free:
        raise InstallError(_("Espaço insuficiente para extrair: precisa de %s, livres %s.")
                           % (titles.human_size(need), titles.human_size(free)))

    # extração temporária (mesma partição do download)
    tmp = None
    sources = {}
    if plan.mode == "as_is":
        sources[None] = file_path
    else:
        tmp = os.path.join(work_dir, "extraindo-%s" % os.getpid())
        shutil.rmtree(tmp, ignore_errors=True)
        extract_members(file_path, kind, [m for m, __ in plan.items], tmp, check)
        for m, __ in plan.items:
            sources[m] = os.path.join(tmp, *_safe_member(m).split("/"))
            if kind == "gz":
                sources[m] = os.path.join(tmp, m)

    try:
        # conflitos: decide tudo antes de mover qualquer arquivo
        conflicts, same = [], []
        for m, dest in plan.items:
            if os.path.exists(dest):
                if os.path.isfile(dest) and os.path.getsize(dest) == os.path.getsize(sources[m]) \
                        and sha1_file(dest) == sha1_file(sources[m]):
                    same.append(dest)
                else:
                    conflicts.append(dest)
        if conflicts:
            raise Conflict(conflicts)
        if same and len(same) == len(plan.items):
            return [d for __, d in plan.items], _("Já estava instalado (mesmo conteúdo)."), True

        installed = []
        for m, dest in plan.items:
            if dest in same:
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            src = sources[m]
            if plan.mode == "as_is":
                # o download fica na mesma partição: move; senão copia
                try:
                    os.replace(src, dest)
                except OSError:
                    shutil.copy2(src, dest)
                    os.remove(src)
            else:
                try:
                    os.replace(src, dest)
                except OSError:
                    shutil.copy2(src, dest)
            installed.append(dest)
        log.info("instalado: %s", installed)
        return installed, plan.note, False
    finally:
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)
