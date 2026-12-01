"""Plataformas suportadas e descoberta das pastas de ROMs.

Ordem de resolução para cada plataforma:
1. Pasta escolhida manualmente pelo usuário (config "platform_dirs").
2. Sistema correspondente no es_systems.cfg do EmulationStation.
3. Varredura das raízes de ROMs (/roms, /roms2) por nomes de pasta conhecidos.

Este módulo só LÊ o sistema de arquivos. Nada é criado, movido ou apagado.
"""
from .i18n import _
import logging
import os
import re

log = logging.getLogger("retrohub.platforms")


class Platform(object):
    def __init__(self, pid, name, short, aliases, extensions, color, note=None):
        self.id = pid
        self.name = name
        self.short = short
        self.aliases = aliases            # nomes de sistema/pasta, em ordem de preferência
        self.default_extensions = extensions
        self.color = color
        self.note = note


PLATFORMS = [
    Platform("nes", "Nintendo (NES)", "NES", ["nes", "famicom"],
             [".nes", ".unif", ".unf", ".zip", ".7z"], (230, 70, 70, 255)),
    Platform("snes", "Super Nintendo", "SNES", ["snes", "sfc", "superfamicom", "sufami"],
             [".sfc", ".smc", ".fig", ".swc", ".bs", ".zip", ".7z"], (140, 110, 230, 255)),
    Platform("gb", "Game Boy", "GB", ["gb", "gameboy"],
             [".gb", ".zip", ".7z"], (150, 190, 70, 255)),
    Platform("gbc", "Game Boy Color", "GBC", ["gbc", "gameboycolor"],
             [".gbc", ".gb", ".zip", ".7z"], (70, 190, 170, 255)),
    Platform("gba", "Game Boy Advance", "GBA", ["gba", "gameboyadvance"],
             [".gba", ".zip", ".7z"], (110, 90, 210, 255)),
    Platform("nds", "Nintendo DS", "NDS", ["nds", "ds"],
             [".nds", ".zip", ".7z"], (200, 200, 210, 255)),
    Platform("n64", "Nintendo 64", "N64", ["n64", "nintendo64"],
             [".z64", ".n64", ".v64", ".zip", ".7z"], (60, 150, 90, 255)),
    Platform("megadrive", "Mega Drive", "MD", ["megadrive", "genesis", "md", "megadrive-japan"],
             [".md", ".gen", ".smd", ".bin", ".zip", ".7z"], (40, 40, 40, 255)),
    Platform("mastersystem", "Master System", "SMS", ["mastersystem", "sms"],
             [".sms", ".zip", ".7z"], (210, 60, 60, 255)),
    Platform("psx", "PlayStation", "PS1", ["psx", "ps1", "playstation"],
             [".chd", ".pbp", ".cue", ".m3u", ".iso", ".img", ".ccd", ".bin"], (120, 120, 140, 255)),
    Platform("psp", "PSP", "PSP", ["psp", "playstationportable"],
             [".iso", ".cso", ".pbp", ".chd"], (60, 60, 70, 255)),
    Platform("arcade", "Arcade", "ARC", ["arcade", "fbneo", "mame2003-plus", "mame2003", "mame2010",
                                         "mame2000", "mame", "fba", "fbalpha", "neogeo", "cps1", "cps2", "cps3"],
             [".zip", ".7z"], (240, 180, 40, 255),
             note="O romset precisa ser da mesma versão do emulador (core) usado."),
]
BY_ID = dict((p.id, p) for p in PLATFORMS)

IGNORED_DIRS = {".retrohub", "media", "images", "videos", "manuals", "snap", "snaps",
                "boxart", "screenshots", "downloaded_images", "imgs"}


# --------------------------------------------------------------------- es_systems
class EsSystem(object):
    def __init__(self, name, fullname, path, extensions, platform, source):
        self.name = name
        self.fullname = fullname
        self.path = path
        self.extensions = extensions
        self.platform = platform
        self.source = source

    def __repr__(self):
        return "EsSystem(%s, %s)" % (self.name, self.path)


_TAG_CACHE = {}


def _tag(block, tag):
    rx = _TAG_CACHE.get(tag)
    if rx is None:
        rx = _TAG_CACHE[tag] = re.compile(r"<%s>(.*?)</%s>" % (tag, tag), re.S | re.I)
    m = rx.search(block)
    return _unescape(m.group(1).strip()) if m else ""


def _unescape(s):
    return (s.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
             .replace("&apos;", "'").replace("&amp;", "&"))


def parse_es_systems(text, source=""):
    """Lê o es_systems.cfg de forma tolerante.

    Usa expressões regulares em vez de um parser XML estrito porque arquivos
    reais costumam ter '&' sem escape dentro de <command>.
    """
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    systems = []
    for block in re.findall(r"<system>(.*?)</system>", text, flags=re.S | re.I):
        name = _tag(block, "name")
        path = _tag(block, "path")
        if not name or not path:
            continue
        ext_raw = _tag(block, "extension")
        exts = sorted(set(e.lower() for e in ext_raw.replace(",", " ").split() if e.startswith(".")))
        path = os.path.normpath(os.path.expanduser(path))
        systems.append(EsSystem(name.lower(), _tag(block, "fullname") or name, path, exts,
                                _tag(block, "platform").lower(), source))
    return systems


def load_es_systems(candidates):
    """Retorna (lista de sistemas, arquivo usado). O primeiro arquivo existente vence."""
    for path in candidates:
        if not path or not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                systems = parse_es_systems(f.read(), path)
            log.info("es_systems: %s (%d sistemas)", path, len(systems))
            return systems, path
        except OSError as e:
            log.warning("não leu %s: %s", path, e)
    return [], None


# --------------------------------------------------------------------- resolução
class PlatformFolder(object):
    def __init__(self, platform):
        self.platform = platform
        self.path = None
        self.source = None          # "manual" | "es_systems" | "varredura"
        self.es_name = None
        self.extensions = list(platform.default_extensions)
        self.candidates = []        # outras pastas que também servem
        self.game_count = None      # preenchido em segundo plano

    @property
    def exists(self):
        return bool(self.path) and os.path.isdir(self.path)

    @property
    def writable(self):
        return self.exists and os.access(self.path, os.W_OK)

    @property
    def status(self):
        if not self.path:
            return _("não encontrada")
        if not self.exists:
            return _("pasta não existe")
        if not self.writable:
            return _("somente leitura")
        return "ok"


def _match_alias(platform, names):
    """Índice do primeiro alias da plataforma presente em names (ou None)."""
    for i, alias in enumerate(platform.aliases):
        if alias in names:
            return i
    return None


def resolve(es_systems, rom_roots, overrides):
    """Monta o mapeamento plataforma -> pasta. Retorna dict id -> PlatformFolder."""
    result = {}
    # índice dos sistemas do ES por nome e por nome da pasta
    # (nome do sistema vale mais que nome da pasta, que vale mais que a tag <platform>)
    by_key = {}
    by_path = dict((os.path.normcase(s.path), s) for s in reversed(es_systems))
    for s in es_systems:
        for tier, key in enumerate((s.name, os.path.basename(s.path).lower(), s.platform)):
            if key:
                lst = by_key.setdefault(key, [])
                if not any(x[1] is s for x in lst):
                    lst.append((tier, s))

    # varredura das raízes
    scanned = {}
    for root in rom_roots:
        try:
            for entry in sorted(os.listdir(root)):
                full = os.path.join(root, entry)
                if os.path.isdir(full):
                    scanned.setdefault(entry.lower(), []).append(full)
        except OSError as e:
            log.warning("não listou %s: %s", root, e)

    for p in PLATFORMS:
        pf = PlatformFolder(p)
        found = []      # (prioridade, caminho, fonte, sistema)
        for i, alias in enumerate(p.aliases):
            for tier, s in by_key.get(alias, []):
                found.append(((tier, i), s.path, "es_systems", s))
        # A tag <platform> só vale quando não há sistema com nome/pasta da plataforma
        # (ex.: "sgb" tem platform=snes, mas não é a pasta do SNES).
        if any(f[0][0] < 2 for f in found):
            found = [f for f in found if f[0][0] < 2]
        if not found:
            for i, alias in enumerate(p.aliases):
                for path in scanned.get(alias, []):
                    found.append(((0, i), path, "varredura", None))
        # sem duplicatas, preferindo pastas que existem
        found.sort(key=lambda f: (0 if os.path.isdir(f[1]) else 1, f[0]))
        seen = []
        for __, path, source, sysobj in found:
            if path in seen:
                continue
            seen.append(path)
            if pf.path is None:
                pf.path, pf.source = path, source
                if sysobj is not None:
                    pf.es_name = sysobj.name
                    if sysobj.extensions:
                        pf.extensions = sysobj.extensions
        pf.candidates = seen[1:]

        manual = overrides.get(p.id)
        if manual:
            manual = os.path.normpath(manual)
            if pf.path and pf.path != manual:
                pf.candidates.insert(0, pf.path)
            pf.path, pf.source = manual, "manual"
            if manual in pf.candidates:
                pf.candidates.remove(manual)
            # sistema do ES que usa essa pasta (se houver) define as extensões
            sysobj = by_path.get(os.path.normcase(manual))
            pf.es_name = sysobj.name if sysobj else None
            pf.extensions = (sysobj.extensions if sysobj and sysobj.extensions
                             else list(p.default_extensions))
        result[p.id] = pf
        log.info("plataforma %-12s -> %s [%s]%s", p.id, pf.path, pf.source,
                 (_(" outras: %s") % pf.candidates) if pf.candidates else "")
    return result


def count_games(path, extensions, max_depth=2, limit=100000):
    """Conta arquivos com as extensões da plataforma (somente leitura)."""
    exts = tuple(e.lower() for e in extensions)
    total = 0
    base_depth = path.rstrip(os.sep).count(os.sep)
    for dirpath, dirnames, filenames in os.walk(path):
        depth = dirpath.rstrip(os.sep).count(os.sep) - base_depth
        dirnames[:] = [d for d in dirnames
                       if not d.startswith(".") and d.lower() not in IGNORED_DIRS and depth < max_depth]
        for fn in filenames:
            if not fn.startswith(".") and fn.lower().endswith(exts):
                total += 1
                if total >= limit:
                    return total
    return total


class PlatformRegistry(object):
    """Estado atual das plataformas, com recarga e override manual."""

    def __init__(self, env, config):
        self.env = env
        self.config = config
        self.folders = {}
        self.es_file = None
        self.es_count = 0
        self.reload()

    def reload(self):
        systems, self.es_file = load_es_systems(self.env.es_systems_candidates)
        self.es_count = len(systems)
        self.folders = resolve(systems, self.env.rom_roots, self.config.get("platform_dirs", {}))
        return self.folders

    def get(self, pid):
        return self.folders.get(pid)

    def ordered(self):
        return [self.folders[p.id] for p in PLATFORMS if p.id in self.folders]

    def set_manual(self, pid, path):
        dirs = dict(self.config.get("platform_dirs", {}))
        if path:
            dirs[pid] = path
        else:
            dirs.pop(pid, None)
        self.config.set("platform_dirs", dirs)
        counts = dict((k, v.game_count) for k, v in self.folders.items())
        self.reload()
        for k, v in self.folders.items():
            if k != pid:
                v.game_count = counts.get(k)

    def found_count(self):
        return sum(1 for f in self.folders.values() if f.exists)
