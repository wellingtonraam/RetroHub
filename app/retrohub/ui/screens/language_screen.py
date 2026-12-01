"""Escolha de idioma (primeira execução e Ajustes → Idioma / Language)."""
from . import Screen
from .. import theme as T
from .. import widgets as W
from ... import i18n


class LanguageScreen(Screen):
    """Mostra as opções nos dois idiomas; A escolhe, e a interface é recriada no idioma novo."""

    def __init__(self, app, first_run=False):
        Screen.__init__(self, app)
        self.first_run = first_run
        codes = [c for c, _ in i18n.LANGUAGES]
        cur = app.config.get("language") or i18n.detect()
        self.sel = codes.index(cur) if cur in codes else 0

    def on_action(self, action):
        n = len(i18n.LANGUAGES)
        if action in ("up", "left"):
            self.sel = (self.sel - 1) % n
        elif action in ("down", "right"):
            self.sel = (self.sel + 1) % n
        elif action == "a":
            self.app.set_language(i18n.LANGUAGES[self.sel][0])
        elif action == "b" and not self.first_run:
            self.app.pop()
        else:
            return False
        return True

    def draw(self, g):
        g.backdrop()
        g.text("RETROHUB", T.W // 2, 150, T.FONT_PIXEL, 34, T.TEXT, align="center", valign="middle")
        g.rect(T.W // 2 - 90, 182, 110, 4, T.ACCENT)
        g.rect(T.W // 2 + 20, 182, 70, 4, T.ACCENT2)
        g.text("Escolha o idioma / Choose language", T.W // 2, 250, T.FONT_SEMI, 24, T.MUTED,
               align="center", valign="middle")
        w, h = 420, 74
        for i, (code, name) in enumerate(i18n.LANGUAGES):
            x, y = (T.W - w) // 2, 310 + i * (h + 18)
            sel = i == self.sel
            g.rrect(x, y, w, h, 18, T.ACCENT if sel else T.PANEL)
            if not sel:
                g.rrect_outline(x, y, w, h, 18, 2, T.LINE)
            g.text(name, x + w // 2, y + h // 2, T.FONT_BOLD, 28, T.ON_ACCENT if sel else T.TEXT,
                   align="center", valign="middle")
        g.text("Ajustes → Idioma / Settings → Language", T.W // 2, 560, T.FONT_BODY, 18, T.DIM,
               align="center", valign="middle")

    def hints(self):
        if self.first_run:
            return [("A", "OK")]
        return [("A", "OK"), ("B", "Voltar")]
