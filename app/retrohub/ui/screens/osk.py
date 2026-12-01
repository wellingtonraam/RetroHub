"""Teclado virtual para digitar com o controle.

A: digita a tecla · B: apaga · Y: espaço · X: maiúsculas/minúsculas
START: confirma · SELECT: cancela. No simulador o teclado físico também digita.
"""
from ...i18n import _
from . import Screen
from .. import theme as T

ROWS = [
    list("1234567890"),
    list("QWERTYUIOP"),
    list("ASDFGHJKL'"),
    list("ZXCVBNM-.:"),
]
URL_ROWS = ROWS + [list("/_?=&%~+#@")]
SPECIAL = [("ESPAÇO", 4, "space"), ("APAGAR", 3, "back"), ("OK", 3, "ok")]
COLS = 10


class OnScreenKeyboard(Screen):
    opaque = False
    text_input = True

    def __init__(self, app, title, on_done, initial="", max_len=48, layout="text"):
        Screen.__init__(self, app)
        self.rows = URL_ROWS if layout == "url" else ROWS
        self.title = title
        self.on_done = on_done
        self.value = initial
        self.max_len = max_len
        self.row = 1
        self.col = 0
        self.upper = False

    # ------------------------------------------------------------ helpers
    def _special_index(self, col):
        acc = 0
        for i, (__, span, __) in enumerate(SPECIAL):
            if col < acc + span:
                return i
            acc += span
        return len(SPECIAL) - 1

    def _special_start(self, idx):
        return sum(s for __, s, __ in SPECIAL[:idx])

    def _type(self, ch):
        if len(self.value) < self.max_len:
            self.value += ch

    def _finish(self, value):
        self.app.pop()
        self.on_done(value)

    def _press_current(self):
        if self.row < len(self.rows):
            ch = self.rows[self.row][self.col]
            self._type(ch if self.upper else ch.lower())
        else:
            kind = SPECIAL[self._special_index(self.col)][2]
            if kind == "space":
                self._type(" ")
            elif kind == "back":
                self.value = self.value[:-1]
            else:
                self._finish(self.value.strip())

    # ------------------------------------------------------------ input
    def on_action(self, action):
        last = len(self.rows)
        if action == "up":
            self.row = (self.row - 1) % (last + 1)
        elif action == "down":
            self.row = (self.row + 1) % (last + 1)
        elif action == "left":
            if self.row == last:
                idx = (self._special_index(self.col) - 1) % len(SPECIAL)
                self.col = self._special_start(idx)
            else:
                self.col = (self.col - 1) % COLS
        elif action == "right":
            if self.row == last:
                idx = (self._special_index(self.col) + 1) % len(SPECIAL)
                self.col = self._special_start(idx)
            else:
                self.col = (self.col + 1) % COLS
        elif action == "a":
            self._press_current()
        elif action == "b":
            self.value = self.value[:-1]
        elif action == "y":
            self._type(" ")
        elif action == "x":
            self.upper = not self.upper
        elif action == "start":
            self._finish(self.value.strip())
        elif action == "select":
            self._finish(None)
        else:
            return False
        return True

    def on_text(self, text):
        for ch in text:
            if ch.isprintable():
                self._type(ch)
        return True

    # ------------------------------------------------------------ draw
    def draw(self, g):
        g.rect(0, 0, T.W, T.H, (0, 0, 0, 150))
        kw, kh, gap = 84, 62, 8
        grid_w = COLS * kw + (COLS - 1) * gap
        pad = 28
        box_w = grid_w + pad * 2
        box_h = 120 + (len(self.rows) + 1) * (kh + gap) + pad
        bx = (T.W - box_w) // 2
        by = T.H - T.FOOTER_H - box_h - 12
        g.rrect(bx, by, box_w, box_h, 18, T.PANEL)
        g.rrect_outline(bx, by, box_w, box_h, 18, 2, T.LINE)

        g.text(self.title, bx + pad, by + 18, T.FONT_SEMI, 18, T.MUTED)
        fy = by + 46
        g.rrect(bx + pad, fy, grid_w, 56, 12, T.SUNKEN)
        shown = g.ellipsize(self.value, T.FONT_SEMI, 26, grid_w - 60) if self.value else ""
        tw = g.text(shown, bx + pad + 18, fy + 28, T.FONT_SEMI, 26, T.TEXT, valign="middle")
        g.rect(bx + pad + 20 + tw, fy + 14, 3, 28, T.ACCENT)
        if not self.value:
            g.text(_("Digite aqui…"), bx + pad + 30, fy + 28, T.FONT_BODY, 22, T.DIM, valign="middle")

        gy = fy + 56 + 18
        for r, keys in enumerate(self.rows):
            for c, ch in enumerate(keys):
                x = bx + pad + c * (kw + gap)
                y = gy + r * (kh + gap)
                sel = r == self.row and c == self.col
                g.rrect(x, y, kw, kh, 10, T.ACCENT if sel else T.PANEL_HI)
                label = ch if self.upper else ch.lower()
                g.text(label, x + kw // 2, y + kh // 2, T.FONT_BOLD, 26,
                       T.ON_ACCENT if sel else T.TEXT, align="center", valign="middle")
        y = gy + len(self.rows) * (kh + gap)
        sel_idx = self._special_index(self.col) if self.row == len(self.rows) else -1
        col = 0
        for i, (label, span, kind) in enumerate(SPECIAL):
            x = bx + pad + col * (kw + gap)
            w = span * kw + (span - 1) * gap
            sel = i == sel_idx
            base = T.ACCENT2 if kind == "ok" else T.PANEL_HI
            g.rrect(x, y, w, kh, 10, T.ACCENT if sel else base)
            g.text(label, x + w // 2, y + kh // 2, T.FONT_BOLD, 22,
                   T.ON_ACCENT if (sel or kind == "ok") else T.TEXT, align="center", valign="middle")
            col += span

    def hints(self):
        return [("A", _("Digitar")), ("B", _("Apagar")), ("Y", _("Espaço")), ("X", "Aa"),
                ("START", "OK"), ("SELECT", _("Cancelar"))]
