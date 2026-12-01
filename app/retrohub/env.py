"""Detecção do ambiente (console x simulador) e caminhos de dados.

Regras:
- No console, dados ficam em ~/.local/share/retrohub e cache em ~/.cache/retrohub
  (partição do sistema, fora da partição de ROMs).
- No simulador, tudo fica dentro de <projeto>/.dev/sim, nunca no disco do sistema.
- Variáveis RETROHUB_DATA, RETROHUB_CACHE e RETROHUB_ROMS sobrescrevem os padrões.
"""
import os
import platform
import sys


def _is_device():
    if os.environ.get("RETROHUB_SIM") == "1":
        return False
    return sys.platform.startswith("linux") and platform.machine() in ("aarch64", "armv7l", "armv8l")


class Env(object):
    def __init__(self, app_dir):
        self.app_dir = app_dir
        self.is_device = _is_device()
        self.assets_dir = os.path.join(app_dir, "assets")
        self.fonts_dir = os.path.join(self.assets_dir, "fonts")

        if self.is_device:
            home = os.path.expanduser("~")
            data = os.path.join(home, ".local", "share", "retrohub")
            cache = os.path.join(home, ".cache", "retrohub")
            roms = [p for p in ("/roms", "/roms2") if os.path.isdir(p)]
            es = [os.path.join(home, ".emulationstation", "es_systems.cfg"),
                  "/etc/emulationstation/es_systems.cfg"]
            self.browse_root = "/"
        else:
            sim = os.path.join(os.path.dirname(app_dir), ".dev", "sim")
            data = os.path.join(sim, "data")
            cache = os.path.join(sim, "cache")
            roms = [os.path.join(sim, "roms")]
            es = [os.path.join(sim, "etc", "emulationstation", "es_systems.cfg")]
            self.browse_root = sim
        env_es = os.environ.get("RETROHUB_ES_SYSTEMS")
        self.es_systems_candidates = [env_es] if env_es else es

        self.data_dir = os.environ.get("RETROHUB_DATA", data)
        self.cache_dir = os.environ.get("RETROHUB_CACHE", cache)
        env_roms = os.environ.get("RETROHUB_ROMS")
        self.rom_roots = env_roms.split(os.pathsep) if env_roms else roms

        for d in [self.data_dir, self.cache_dir] + ([] if self.is_device else self.rom_roots):
            try:
                os.makedirs(d, exist_ok=True)
            except OSError:
                pass

    @property
    def mode_label(self):
        return "Console" if self.is_device else "Simulador"
