"""Informações do sistema e do runtime (útil para diagnóstico no console)."""
from ...i18n import _
import platform
import sys

import sdl2

from . import Screen
from .. import theme as T
from .. import widgets as W
from ... import VERSION, sysinfo


class SystemInfoScreen(Screen):
    def __init__(self, app):
        Screen.__init__(self, app)
        self.rows = []
        self.scroll = 0

    def on_enter(self):
        self.refresh()

    def refresh(self):
        app = self.app
        v = sdl2.SDL_version()
        sdl2.SDL_GetVersion(v)
        rss = sysinfo.process_rss_mb()
        total, avail = sysinfo.mem_total_free_mb()
        bat, charging = sysinfo.battery()
        net = sysinfo.network_up()
        rows = [
            ("RetroHub", VERSION),
            (_("Modo"), app.env.mode_label),
            (_("Python"), sys.version.split()[0]),
            (_("Sistema"), "%s %s" % (platform.system(), platform.machine())),
            ("SDL", "%d.%d.%d" % (v.major, v.minor, v.patch)),
            (_("Driver de vídeo"), app.video_driver),
            (_("Renderer"), app.renderer_name),
            (_("Tela"), _("%dx%d (lógica 1024x768)") % (app.output_w, app.output_h)),
            (_("RAM do RetroHub"), "%.1f MB" % rss if rss else "—"),
            (_("RAM do sistema"), _("%.0f MB livres de %.0f MB") % (avail, total) if total else "—"),
            (_("Bateria"), ("%d%%%s" % (bat, _(" (carregando)") if charging else "")) if bat is not None else "—"),
            (_("Rede"), "conectada" if net else ("desconectada" if net is False else "—")),
            (_("Dados"), app.env.data_dir),
            (_("Cache"), app.env.cache_dir),
            (_("Raízes de ROMs"), ", ".join(app.env.rom_roots) or _("nenhuma encontrada")),
        ]
        for dev in app.input.devices.values():
            rows.append((_("Controle"), "%s [%s]" % (dev.name, _(dev.mode))))
            rows.append(("  GUID", dev.guid))
        if not app.input.devices:
            rows.append((_("Controle"), _("nenhum joystick detectado")))
        self.rows = rows

    def on_action(self, action):
        if action == "b":
            self.app.pop()
        elif action == "down":
            self.scroll = min(self.scroll + 1, max(0, len(self.rows) - 13))
        elif action == "up":
            self.scroll = max(0, self.scroll - 1)
        elif action == "a":
            self.refresh()
        return True

    def draw(self, g):
        g.backdrop()
        g.text(_("INFORMAÇÕES DO SISTEMA"), T.MARGIN, 36, T.FONT_PIXEL, 20, T.ACCENT)
        W.panel(g, T.MARGIN, 90, T.W - 2 * T.MARGIN, 610)
        y = 110
        for key, val in self.rows[self.scroll:self.scroll + 13]:
            g.text(key, T.MARGIN + 24, y, T.FONT_SEMI, 20, T.MUTED)
            g.text(str(val), T.MARGIN + 280, y, T.FONT_BODY, 20, T.TEXT, max_w=T.W - 2 * T.MARGIN - 310)
            y += 45

    def hints(self):
        return [("A", _("Atualizar")), ("B", _("Voltar"))]
