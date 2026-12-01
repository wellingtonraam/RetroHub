"""Aba Explorar: catálogo em grade de capas, com filtro por plataforma e gênero."""
from ...i18n import _
from collections import Counter

from . import Panel
from .search_panel import FILTERS
from .. import cards
from .. import theme as T
from .. import widgets as W
from ...platforms import BY_ID

COLS = 5
GAP = 16
CARD_H = 222
SORTS = [("recent", "Recentes"), ("title", "A–Z")]


class ExplorePanel(Panel):
    def __init__(self, screen):
        Panel.__init__(self, screen)
        self.filter_idx = 0
        self.genre = None
        self.genres = []
        self.sort = 0
        self.focus = "grid"          # platforms | genres | grid
        self.all = []
        self.items = []
        self.sel = 0
        self.scroll_y = 0.0
        self.busy = False
        self._seq = 0
        self._version = None

    def on_show(self):
        if self._version != self.app.data_version:
            self.run()

    def update(self, dt):
        moving = False
        target = self._target_scroll()
        if abs(target - self.scroll_y) > 0.5:
            self.scroll_y += (target - self.scroll_y) * min(1.0, dt * 14)
            moving = True
        else:
            self.scroll_y = float(target)
        if self._version != self.app.data_version and not self.busy:
            self.run()
            moving = True
        return moving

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
                self.all = []
            else:
                self.all = result[0]
            counts = Counter(g for r in self.all for g in r.genres[:3])
            self.genres = [g for g, __ in counts.most_common(14)]
            if self.genre not in self.genres:
                self.genre = None
            self._apply()
        self.app.tasks.submit(search, self.app.store, "", FILTERS[self.filter_idx], 1500,
                              SORTS[self.sort][0], self.app.catalog, on_done=done, on_error=done)

    def _apply(self):
        if self.genre:
            g = self.genre.lower()
            self.items = [r for r in self.all if g in (x.lower() for x in r.genres)]
        else:
            self.items = list(self.all)
        self.sel = min(self.sel, max(0, len(self.items) - 1))

    # ------------------------------------------------------------ layout
    def _grid_top(self):
        return 96

    def _target_scroll(self):
        row = self.sel // COLS
        return max(0, row - 1) * (CARD_H + GAP) if row > 0 else 0

    # ------------------------------------------------------------ input
    def on_action(self, action):
        if action == "y":
            self.sort = (self.sort + 1) % len(SORTS)
            self.run()
            self.app.toast(_("Ordenar: %s") % SORTS[self.sort][1])
            return True
        if self.focus == "platforms":
            if action in ("left", "right"):
                self.filter_idx = (self.filter_idx + (1 if action == "right" else -1)) % len(FILTERS)
                self.genre = None
                self.sel = 0
                self.run()
            elif action == "down":
                self.focus = "genres" if self.genres else "grid"
            else:
                return False
            return True
        if self.focus == "genres":
            opts = [None] + self.genres
            idx = opts.index(self.genre) if self.genre in opts else 0
            if action in ("left", "right"):
                self.genre = opts[(idx + (1 if action == "right" else -1)) % len(opts)]
                self.sel = 0
                self._apply()
            elif action == "up":
                self.focus = "platforms"
            elif action == "down" and self.items:
                self.focus = "grid"
            else:
                return False
            return True
        n = len(self.items)
        if action == "up":
            if self.sel < COLS:
                self.focus = "genres" if self.genres else "platforms"
            else:
                self.sel -= COLS
        elif action == "down" and n:
            self.sel = min(n - 1, self.sel + COLS)
        elif action == "left" and n:
            self.sel = max(0, self.sel - 1)
        elif action == "right" and n:
            self.sel = min(n - 1, self.sel + 1)
        elif action == "a" and n:
            from .game_screen import GameScreen
            self.app.push(GameScreen(self.app, self.items[self.sel]))
        elif action == "select_tap" and n:
            from .image_viewer import ImageViewer
            from ...catalog import gallery_urls
            r = self.items[self.sel]
            self.app.push(ImageViewer(self.app, gallery_urls(r), 0, r.title))
        else:
            return False
        return True

    # ------------------------------------------------------------ desenho
    def _chips(self, g, x, y, w, labels, sel_idx, focused):
        cx = x
        start = max(0, sel_idx - 6)
        for i in range(start, len(labels)):
            label = labels[i]
            tw, __ = g.measure(label, T.FONT_SEMI, 16)
            cw = tw + 26
            if cx + cw > x + w:
                break
            sel = i == sel_idx
            if sel:
                g.rrect(cx, y, cw, 34, 17, T.ACCENT if focused else T.PANEL_HI)
            else:
                g.rrect_outline(cx, y, cw, 34, 17, 1, T.LINE)
            g.text(label, cx + cw // 2, y + 17, T.FONT_SEMI, 16,
                   T.ON_ACCENT if (sel and focused) else (T.TEXT if sel else T.MUTED),
                   align="center", valign="middle")
            cx += cw + 8

    def draw(self, g, x, y, w, h):
        plats = ["Todas"] + [BY_ID[p].short for p in FILTERS[1:]]
        self._chips(g, x, y, w - 150, plats, self.filter_idx, self.focus == "platforms")
        sort_label = "Y  " + SORTS[self.sort][1]
        g.text(sort_label, x + w, y + 17, T.FONT_SEMI, 16, T.MUTED, align="right", valign="middle")
        genres = ["Todos os gêneros"] + self.genres
        gi = genres.index(self.genre) if self.genre in genres else 0
        self._chips(g, x, y + 44, w - 90, genres, gi, self.focus == "genres")

        top = y + self._grid_top()
        gh = h - self._grid_top()
        if self.busy and not self.items:
            g.text(_("Carregando catálogo…"), x + w // 2, top + gh // 2, T.FONT_BODY, 20, T.DIM, align="center")
            return
        if not self.items:
            W.empty_state(g, x, top, w, gh, _("Nada por aqui"), _("Nenhum jogo nas fontes ativas para esse filtro. "
                          "Sincronize ou adicione fontes na aba Fontes."))
            return
        cw = (w - GAP * (COLS - 1)) // COLS
        g.push_clip(x - 8, top - 8, w + 16, gh + 8)
        first_row = int(self.scroll_y // (CARD_H + GAP))
        for row in range(first_row, first_row + 4):
            for col in range(COLS):
                i = row * COLS + col
                if i >= len(self.items):
                    break
                cy = top + row * (CARD_H + GAP) - int(self.scroll_y)
                if cy > top + gh:
                    break
                cards.game_card(g, self.app, self.items[i], x + col * (cw + GAP), cy, cw, CARD_H,
                                selected=(self.focus == "grid" and i == self.sel))
        g.pop_clip()
        g.text("%d/%d" % (self.sel + 1, len(self.items)), x + w, y + 61, T.FONT_SEMI, 14, T.DIM,
               align="right", valign="middle")

    def hints(self):
        if self.focus in ("platforms", "genres"):
            return [("ESQ/DIR", _("Filtrar")), ("Y", _("Ordenar"))]
        return [("A", _("Ver jogo")), ("SELECT", _("Imagens")), ("Y", _("Ordenar"))]
