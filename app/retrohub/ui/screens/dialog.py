"""Diálogos modais: confirmação e menu de ações."""
from ...i18n import _
import os

from . import Screen
from .. import theme as T
from .. import widgets as W


class ActionMenu(Screen):
    """Caixa com título, linhas de informação e uma lista de opções."""
    opaque = False

    def __init__(self, app, title, options, info=None):
        Screen.__init__(self, app)
        self.title = title
        self.info = info or []
        items = []
        for opt in options:
            label, cb = opt[0], opt[1]
            detail = opt[2] if len(opt) > 2 else None
            items.append({"label": label, "detail": detail, "action": self._wrap(cb)})
        self.menu = W.ListMenu(items, item_h=54)

    def _wrap(self, cb):
        def run():
            self.app.pop()
            if cb:
                cb()
        return run

    def on_action(self, action):
        if action == "b":
            self.app.pop()
            return True
        return self.menu.on_action(action)

    def _info_lines(self, g, width):
        out = []
        for key, val in self.info:
            is_path = os.sep in val or "/" in val
            lines = [val] if is_path else g.wrap(val, T.FONT_BODY, 18, width)[:3]
            out.append((key, lines, is_path))
        return out

    def draw(self, g):
        g.rect(0, 0, T.W, T.H, (0, 0, 0, 160))
        w = 760
        info = self._info_lines(g, w - 232)
        info_h = sum(len(lines) for __, lines, __ in info) * 26 + len(info) * 4
        h = 96 + info_h + (16 if self.info else 0) + len(self.menu.items) * self.menu.item_h + 20
        x, y = (T.W - w) // 2, max(20, (T.H - T.FOOTER_H - h) // 2)
        g.rrect(x, y, w, h, 18, T.PANEL)
        g.rrect_outline(x, y, w, h, 18, 2, T.LINE)
        g.text(self.title, x + 32, y + 28, T.FONT_BOLD, 26, T.TEXT, max_w=w - 64)
        ly = y + 80
        for key, lines, is_path in info:
            g.text(key, x + 32, ly, T.FONT_SEMI, 18, T.MUTED)
            for line in lines:
                g.text(line, x + 200, ly, T.FONT_BODY, 18, T.TEXT, max_w=w - 232,
                       cut="start" if is_path else "end")
                ly += 26
            ly += 4
        if self.info:
            ly += 8
            g.rect(x + 32, ly, w - 64, 1, T.LINE)
            ly += 8
        self.menu.draw(g, x + 16, ly, w - 32, len(self.menu.items) * self.menu.item_h)

    def hints(self):
        return [("A", _("Selecionar")), ("B", _("Voltar"))]


class ConfirmDialog(Screen):
    opaque = False

    def __init__(self, app, title, message, on_yes, yes="Sim", no="Cancelar", danger=False, on_no=None):
        Screen.__init__(self, app)
        self.on_no = on_no
        self.title = title
        self.message = message
        self.on_yes = on_yes
        self.labels = [no, yes]
        self.sel = 0
        self.danger = danger

    def on_action(self, action):
        if action in ("left", "right"):
            self.sel = 1 - self.sel
            return True
        if action == "b":
            self.app.pop()
            return True
        if action == "a":
            self.app.pop()
            if self.sel == 1:
                self.on_yes()
            elif self.on_no:
                self.on_no()
            return True
        return False

    def draw(self, g):
        g.rect(0, 0, T.W, T.H, (0, 0, 0, 160))
        w, h = 620, 280
        x, y = (T.W - w) // 2, (T.H - h) // 2
        g.rrect(x, y, w, h, 18, T.PANEL)
        g.rrect_outline(x, y, w, h, 18, 2, T.LINE)
        g.text(self.title, x + 36, y + 30, T.FONT_BOLD, 28, T.TEXT, max_w=w - 72)
        ly = y + 82
        for line in g.wrap(self.message, T.FONT_BODY, 20, w - 72)[:3]:
            g.text(line, x + 36, ly, T.FONT_BODY, 20, T.MUTED)
            ly += 28
        bw, bh = 200, 52
        for i, label in enumerate(self.labels):
            bx = x + w - 36 - (2 - i) * (bw + 16) + 16
            by = y + h - bh - 28
            sel = i == self.sel
            color = (T.ERR if self.danger else T.ACCENT) if (sel and i == 1) else (T.PANEL_HI if not sel else T.ACCENT2)
            g.rrect(bx, by, bw, bh, 12, color)
            g.text(label, bx + bw // 2, by + bh // 2, T.FONT_BOLD, 20,
                   T.ON_ACCENT if sel else T.TEXT, align="center", valign="middle")

    def hints(self):
        return [("A", _("Confirmar")), ("B", _("Voltar"))]
