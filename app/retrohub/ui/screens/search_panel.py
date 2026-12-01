"""Aba Pesquisa: campo de busca, filtro por plataforma e resultados agrupados."""
from ...i18n import _, plural
from . import Panel
from .osk import OnScreenKeyboard
from .. import cards
from .. import theme as T
from .. import widgets as W
from ...platforms import BY_ID, PLATFORMS

FILTERS = [None] + [p.id for p in PLATFORMS]


class SearchPanel(Panel):
    ROW_H = 70

    def __init__(self, screen):
        Panel.__init__(self, screen)
        self.query = ""
        self.filter_idx = 0
        self.focus = "field"         # field | filter | results
        self.results = []
        self.sel = 0
        self.scroll = 0
        self.busy = False
        self.elapsed = 0.0
        self._seq = 0
        self._version = None
        self._pending = False

    @property
    def platform(self):
        return FILTERS[self.filter_idx]

    def on_show(self):
        if self._version != self.app.data_version:
            self.run()

    def update(self, dt):
        if self._version != self.app.data_version and not self.busy:
            self.run()
            return True
        return False

    def run(self):
        from ...search import search
        self._seq += 1
        seq = self._seq
        self._version = self.app.data_version
        self.busy = True

        def done(result):
            if seq != self._seq:
                return
            self.busy = False
            if isinstance(result, Exception):
                self.results = []
                self.app.toast(_("Erro na pesquisa: %s") % result)
                return
            self.results, self.elapsed = result
            self.sel = 0
            self.scroll = 0
        self.app.tasks.submit(search, self.app.store, self.query, self.platform, 400, None, self.app.catalog,
                              on_done=done, on_error=done)

    def _typed(self, value):
        if value is not None and value != self.query:
            self.query = value
            self.results = []          # evita abrir um resultado da busca anterior
            self.sel = 0
            self.run()
            if value:
                self.focus = "results" if self.results or self.busy else "field"

    # ------------------------------------------------------------ input
    def on_action(self, action):
        if action == "x" or (action == "a" and self.focus == "field"):
            self.app.push(OnScreenKeyboard(self.app, _("Pesquisar jogos"), self._typed, self.query))
            return True
        if action == "y" and self.query:
            self.query = ""
            self.run()
            return True
        if self.focus == "field":
            if action == "down":
                self.focus = "filter"
                return True
            return False
        if self.focus == "filter":
            if action in ("left", "right"):
                self.filter_idx = (self.filter_idx + (1 if action == "right" else -1)) % len(FILTERS)
                self.run()
            elif action == "up":
                self.focus = "field"
            elif action == "down" and self.results:
                self.focus = "results"
            else:
                return False
            return True
        # results
        n = len(self.results)
        if action == "up":
            if self.sel == 0:
                self.focus = "filter"
            else:
                self.sel -= 1
        elif action == "down" and n:
            self.sel = min(n - 1, self.sel + 1)
        elif action == "left" and n:
            self.sel = max(0, self.sel - 6)
        elif action == "right" and n:
            self.sel = min(n - 1, self.sel + 6)
        elif action == "a" and n:
            from .game_screen import GameScreen
            self.app.push(GameScreen(self.app, self.results[self.sel]))
        else:
            return False
        return True

    # ------------------------------------------------------------ desenho
    def draw(self, g, x, y, w, h):
        # campo
        focused = self.focus == "field"
        g.rrect(x, y, w, 60, 14, T.PANEL_HI if focused else T.PANEL)
        if focused:
            g.rrect_outline(x, y, w, 60, 14, 2, T.ACCENT)
        if self.query:
            g.text(self.query, x + 24, y + 30, T.FONT_SEMI, 24, T.TEXT, valign="middle", max_w=w - 220)
        else:
            g.text(_("Pesquisar em todas as fontes…"), x + 24, y + 30, T.FONT_BODY, 22, T.DIM, valign="middle")
        W.button_glyph(g, x + w - 52, y + 16, "X")

        # filtros
        fy = y + 74
        ffocus = self.focus == "filter"
        cx = x
        start = max(0, self.filter_idx - 7)
        for i in range(start, len(FILTERS)):
            pid = FILTERS[i]
            label = _("Todas") if pid is None else BY_ID[pid].short
            tw, __ = g.measure(label, T.FONT_SEMI, 17)
            cw = tw + 28
            if cx + cw > x + w:
                break
            sel = i == self.filter_idx
            if sel:
                g.rrect(cx, fy, cw, 36, 18, T.ACCENT if ffocus else T.PANEL_HI)
            else:
                g.rrect_outline(cx, fy, cw, 36, 18, 1, T.LINE)
            g.text(label, cx + cw // 2, fy + 18, T.FONT_SEMI, 17,
                   T.ON_ACCENT if (sel and ffocus) else (T.TEXT if sel else T.MUTED),
                   align="center", valign="middle")
            cx += cw + 8

        # resultados
        ry0 = fy + 50
        rh = h - (ry0 - y)
        W.panel(g, x, ry0, w, rh)
        head = _("Pesquisando…") if self.busy else (
            plural(len(self.results), "%d resultado", "%d resultados") if self.query
            else _("Adicionados recentemente"))
        if not self.busy and self.results:
            head += "  ·  %.0f ms" % (self.elapsed * 1000)
        g.text(head, x + 20, ry0 + 12, T.FONT_SEMI, 17, T.MUTED)
        if not self.results and not self.busy:
            msg = (_("Nenhum jogo encontrado. Tente outro nome ou outra plataforma.") if self.query
                   else _("Nenhum jogo nas fontes ativas. Vá em Fontes para sincronizar."))
            g.text(msg, x + w // 2, ry0 + rh // 2, T.FONT_BODY, 20, T.DIM, align="center")
            return
        list_y = ry0 + 40
        visible = max(1, (rh - 48) // self.ROW_H)
        if self.sel < self.scroll:
            self.scroll = self.sel
        elif self.sel >= self.scroll + visible:
            self.scroll = self.sel - visible + 1
        g.push_clip(x, list_y, w, rh - 44)
        for i in range(self.scroll, min(len(self.results), self.scroll + visible)):
            r = self.results[i]
            iy = list_y + (i - self.scroll) * self.ROW_H
            sel = self.focus == "results" and i == self.sel
            if sel:
                g.rrect(x + 8, iy, w - 16, self.ROW_H - 6, 12, T.PANEL_HI)
                g.rrect(x + 8, iy, 5, self.ROW_H - 6, 2, T.ACCENT)
            cards.cover(g, self.app, r, x + 22, iy + 5, 70, self.ROW_H - 16, radius=8)
            g.text(r.title, x + 108, iy + 8, T.FONT_SEMI, 22, T.TEXT, max_w=w - 280)
            tw = cards.platform_tag(g, x + 108, iy + 38, r.platform, h=20)
            bits = [plural(len(r.options), "%d opção", "%d opções"), ", ".join(r.sources)]
            dev = r.extra.get("developer")
            if dev:
                bits.append(dev)
            g.text("  ·  ".join(bits), x + 116 + tw, iy + 48, T.FONT_BODY, 15, T.MUTED, valign="middle",
                   max_w=w - 300 - tw)
            size = r.size_label
            year = r.extra.get("year")
            right = " · ".join(s for s in (year, size) if s)
            if right:
                g.text(right, x + w - 24, iy + (self.ROW_H - 6) // 2, T.FONT_SEMI, 17, T.MUTED,
                       align="right", valign="middle")
        g.pop_clip()

    def hints(self):
        if self.focus == "filter":
            return [("ESQ/DIR", _("Plataforma")), ("X", _("Digitar"))]
        if self.focus == "results":
            return [("A", _("Abrir")), ("X", _("Digitar")), ("Y", _("Limpar"))]
        return [("A", _("Digitar")), ("Y", _("Limpar"))]
