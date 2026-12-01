"""Configurações persistidas em JSON, com gravação atômica."""
import json
import logging
import os

log = logging.getLogger("retrohub.config")

DEFAULTS = {
    "joy_maps": {},          # GUID do controle -> lista de entradas de mapeamento bruto
    "show_perf": False,
}


class Config(object):
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "config.json")
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except FileNotFoundError:
            pass
        except (OSError, ValueError) as e:
            log.warning("config inválida (%s), usando padrões", e)

    def save(self):
        tmp = self.path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.path)
        except OSError as e:
            log.error("falha ao salvar config: %s", e)

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value, save=True):
        self.data[key] = value
        if save:
            self.save()
