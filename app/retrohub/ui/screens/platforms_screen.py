"""Pastas de ROMs: mostra o que foi detectado e permite ajuste manual."""
from ...i18n import _, plural
import os

from . import Screen
from .dialog import ActionMenu
from .. import theme as T
from .. import widgets as W

SOURCE_LABEL = {"es_systems": "EmulationStation", "varredura": "varredura", "manual": "manual"}
STATUS_COLOR = {"ok": T.OK, "não encontrada": T.DIM, "pasta não existe": T.WARN, "somente leitura": T.WARN}


def platform_chip(g, x, y, w, h, platform, dim=False):
    c = platform.color
    g.rrect(x, y, w, h, 8, (c[0], c[1], c[2], 90 if dim else 255))
    light = (c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114) > 150
    g.text(platform.short, x + w // 2, y + h // 2, T.FONT_BOLD, 16,
           (20, 14, 38, 255) if light else (255, 255, 255, 255), align="center", valign="middle")


class PlatformsScreen(Screen):
    ROW_H = 46

    def __init__(self, app):
        Screen.__init__(self, app)
        self.sel = 0
        self.scroll = 0

    @property
    def folders(self):
        return self.app.platforms.ordered()

    def on_action(self, action):
        n = len(self.folders)
        if action == "up":
            self.sel = (self.sel - 1) % n
        elif action == "down":
            self.sel = (self.sel + 1) % n
        elif action == "b":
            self.app.pop()
        elif action == "y":
            self.app.reload_platforms()
            self.app.toast(_("Pastas detectadas novamente"))
        elif action == "a":
            self._open(self.folders[self.sel])
        else:
            return False
        return True

    def _open(self, pf):
        p = pf.platform
        info = [
            (_("Pasta"), pf.path or _("não encontrada")),
            (_("Situação"), pf.status),
            (_("Origem"), SOURCE_LABEL.get(pf.source, "—")),
        ]
        if pf.es_name:
            info.append((_("Sistema no ES"), pf.es_name))
        info.append((_("Extensões"), " ".join(pf.extensions)))
        if p.note:
            info.append((_("Atenção"), p.note))
        options = [(_("Escolher outra pasta…"), lambda: self._browse(pf))]
        for cand in pf.candidates[:3]:
            options.append((_("Usar a pasta “%s”") % os.path.basename(cand),
                            lambda c=cand: self._set(pf, c), cand))
        if pf.source == "manual":
            options.append((_("Voltar para a detecção automática"), lambda: self._set(pf, None)))
        self.app.push(ActionMenu(self.app, p.name, options, info=info))

    def _browse(self, pf):
        from .folder_browser import FolderBrowser
        start = pf.path if pf.exists else (self.app.env.rom_roots[0] if self.app.env.rom_roots else None)
        self.app.push(FolderBrowser(self.app, _("Pasta para %s") % pf.platform.name, start,
                                    lambda path: self._set(pf, path)))

    def _set(self, pf, path):
        self.app.platforms.set_manual(pf.platform.id, path)
        self.app.count_games(only=pf.platform.id)
        new = self.app.platforms.get(pf.platform.id)
        if path:
            self.app.toast(_("%s agora usa a pasta “%s”") % (pf.platform.name, os.path.basename(path)))
        else:
            self.app.toast(_("%s: detecção automática") % pf.platform.short)
        return new

    def draw(self, g):
        g.backdrop()
        g.text(_("PASTAS DE ROMS"), T.MARGIN, 30, T.FONT_PIXEL, 20, T.ACCENT)
        reg = self.app.platforms
        if reg.es_file:
            sub = _("Lido de %s (%d sistemas)") % (reg.es_file, reg.es_count)
        else:
            sub = _("es_systems.cfg não encontrado: pastas encontradas por varredura")
        g.text(sub, T.MARGIN, 66, T.FONT_BODY, 18, T.MUTED, max_w=T.W - 2 * T.MARGIN, cut="start")

        x, y, w = T.MARGIN, 100, T.W - 2 * T.MARGIN
        h = T.H - T.FOOTER_H - y - 12
        W.panel(g, x, y, w, h)
        rows = self.folders
        visible = (h - 16) // self.ROW_H
        if self.sel < self.scroll:
            self.scroll = self.sel
        elif self.sel >= self.scroll + visible:
            self.scroll = self.sel - visible + 1
        ry = y + 8
        for i in range(self.scroll, min(len(rows), self.scroll + visible)):
            pf = rows[i]
            sel = i == self.sel
            if sel:
                g.rrect(x + 8, ry, w - 16, self.ROW_H - 4, 10, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, self.ROW_H - 4, 2, T.ACCENT)
            cy = ry + (self.ROW_H - 4) // 2
            platform_chip(g, x + 24, cy - 14, 58, 28, pf.platform, dim=not pf.exists)
            g.text(pf.platform.name, x + 96, cy, T.FONT_SEMI, 20, T.TEXT if pf.exists else T.MUTED,
                   valign="middle", max_w=230)
            path = pf.path or "—"
            g.text(path, x + 336, cy, T.FONT_BODY, 17, T.MUTED, valign="middle", max_w=380, cut="start")
            right = x + w - 24
            status = pf.status
            if status == "ok":
                if pf.game_count is None:
                    label, color = _("contando…"), T.DIM
                else:
                    label, color = plural(pf.game_count, "%d item", "%d itens"), T.TEXT
            else:
                label, color = status, STATUS_COLOR.get(status, T.MUTED)
            g.text(label, right, cy, T.FONT_SEMI, 17, color, align="right", valign="middle")
            if pf.source == "manual":
                tw, __ = g.measure(label, T.FONT_SEMI, 17)
                g.text("manual", right - tw - 14, cy, T.FONT_SEMI, 14, T.ACCENT2, align="right", valign="middle")
            ry += self.ROW_H

    def hints(self):
        return [("A", _("Detalhes")), ("Y", _("Detectar de novo")), ("B", _("Voltar"))]
