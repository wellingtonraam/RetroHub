"""Navegador de pastas (somente leitura) para escolher um diretório com o controle."""
from ...i18n import _
import os

from . import Screen
from .. import theme as T
from .. import widgets as W


class FolderBrowser(Screen):
    ROW_H = 50

    def __init__(self, app, title, start, on_pick, file_exts=None):
        """file_exts: se informado, lista também arquivos com essas extensões e A escolhe o arquivo."""
        Screen.__init__(self, app)
        self.title = title
        self.file_exts = tuple(e.lower() for e in file_exts) if file_exts else None
        self.files = set()
        self.on_pick = on_pick
        self.root = os.path.normpath(app.env.browse_root)
        self.path = None
        self.entries = []
        self.sel = 0
        self.scroll = 0
        self.error = None
        self._go(start if start and os.path.isdir(start) else self.root)

    def _go(self, path, select_name=None):
        path = os.path.normpath(path)
        try:
            listing = [n for n in os.listdir(path) if not n.startswith(".")]
            names = sorted((n for n in listing if os.path.isdir(os.path.join(path, n))), key=lambda s: s.lower())
            files = []
            if self.file_exts:
                files = sorted((n for n in listing if n.lower().endswith(self.file_exts)
                                and os.path.isfile(os.path.join(path, n))), key=lambda s: s.lower())
            self.files = set(files)
            names += files
            self.error = None
        except OSError as e:
            self.error = _("Não foi possível abrir: %s") % e.strerror
            return
        self.path = path
        self.entries = ([".."] if self._can_go_up() else []) + names
        self.sel = self.entries.index(select_name) if select_name in self.entries else 0
        self.scroll = 0

    def _can_go_up(self):
        parent = os.path.dirname(self.path) if self.path else None
        return bool(parent) and parent != self.path and self.path != self.root

    def _up(self):
        if self._can_go_up():
            name = os.path.basename(self.path)
            self._go(os.path.dirname(self.path), select_name=name)
            return True
        return False

    def _pick(self):
        if not os.access(self.path, os.W_OK):
            self.app.toast(_("Essa pasta é somente leitura."))
            return
        path = self.path
        self.app.pop()
        self.on_pick(path)

    def on_action(self, action):
        n = len(self.entries)
        if action == "up" and n:
            self.sel = (self.sel - 1) % n
        elif action == "down" and n:
            self.sel = (self.sel + 1) % n
        elif action == "left":
            self.sel = max(0, self.sel - 8)
        elif action == "right":
            self.sel = min(max(0, n - 1), self.sel + 8)
        elif action == "a" and n:
            name = self.entries[self.sel]
            if name == "..":
                self._up()
            elif name in self.files:
                full = os.path.join(self.path, name)
                self.app.pop()
                self.on_pick(full)
            else:
                self._go(os.path.join(self.path, name))
        elif action == "b":
            if not self._up():
                self.app.pop()
        elif action in ("start", "x") and not self.file_exts:
            self._pick()
        elif action == "select":
            self.app.pop()
        else:
            return False
        return True

    def draw(self, g):
        g.backdrop()
        g.text(self.title.upper(), T.MARGIN, 30, T.FONT_PIXEL, 18, T.ACCENT, max_w=T.W - 2 * T.MARGIN)
        x, w = T.MARGIN, T.W - 2 * T.MARGIN
        g.rrect(x, 64, w, 48, 12, T.SUNKEN)
        g.text(self.path or "", x + 18, 88, T.FONT_SEMI, 20, T.TEXT, valign="middle", max_w=w - 36, cut="start")
        y = 124
        h = T.H - T.FOOTER_H - y - 12
        W.panel(g, x, y, w, h)
        if self.error:
            g.text(self.error, x + 24, y + 20, T.FONT_SEMI, 18, T.ERR, max_w=w - 48)
            y += 30
        if not self.entries:
            g.text(_("Nenhuma subpasta aqui."), x + 24, y + 24, T.FONT_BODY, 20, T.MUTED)
            return
        visible = (h - 16) // self.ROW_H
        if self.sel < self.scroll:
            self.scroll = self.sel
        elif self.sel >= self.scroll + visible:
            self.scroll = self.sel - visible + 1
        ry = y + 8
        for i in range(self.scroll, min(len(self.entries), self.scroll + visible)):
            name = self.entries[i]
            sel = i == self.sel
            if sel:
                g.rrect(x + 8, ry, w - 16, self.ROW_H - 4, 10, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, self.ROW_H - 4, 2, T.ACCENT)
            if name == "..":
                label = "..  (pasta anterior)"
            elif name in self.files:
                label = name
            else:
                label = name + "/"
            g.text(label, x + 32, ry + (self.ROW_H - 4) // 2, T.FONT_SEMI if sel else T.FONT_BODY, 20,
                   T.TEXT if name != ".." else T.MUTED, valign="middle", max_w=w - 64)
            ry += self.ROW_H
        if len(self.entries) > visible:
            g.text("%d/%d" % (self.sel + 1, len(self.entries)), x + w - 20, y + h - 30, T.FONT_SEMI, 16,
                   T.DIM, align="right")

    def hints(self):
        if self.file_exts:
            return [("A", _("Abrir / escolher")), ("B", _("Voltar")), ("SELECT", _("Cancelar"))]
        return [("A", _("Abrir")), ("START", _("Usar esta pasta")), ("B", _("Voltar")), ("SELECT", _("Cancelar"))]
