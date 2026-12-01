"""Aba Início: destaque, adicionados recentemente e plataformas do console."""
from ...i18n import _
import time

from . import Panel
from .. import cards
from .. import theme as T
from ... import STAGE

N_FEATURED = 5
RECENT_N = 14
CARD_W, CARD_H = 150, 196


class HomePanel(Panel):
    def __init__(self, screen):
        Panel.__init__(self, screen)
        self.row = 0              # 0 destaque · 1 recentes · 2 plataformas
        self.featured = []
        self.recent = []
        self.feat_idx = 0
        self.rec_idx = 0
        self.plat_idx = 0
        self.rec_scroll = 0.0
        self.busy = False
        self._version = None
        self._seq = 0
        self._auto_t = 0.0

    def on_show(self):
        if self._version != self.app.data_version:
            self.run()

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
            items = [] if isinstance(result, Exception) else result[0]
            self.recent = items[:RECENT_N]
            # destaque: jogos com imagem e descrição, rodando diariamente
            pool = [r for r in items if r.extra.get("description") and (r.extra.get("screenshots"))
                    and r.extra.get("typetag", "game") == "game"]
            if pool:
                day = int(time.time() // 86400)
                start = (day * N_FEATURED) % len(pool)
                self.featured = (pool[start:] + pool[:start])[:N_FEATURED]
            else:
                self.featured = items[:N_FEATURED]
            self.feat_idx = min(self.feat_idx, max(0, len(self.featured) - 1))
        self.app.tasks.submit(search, self.app.store, "", None, 300, "recent", self.app.catalog,
                              on_done=done, on_error=done)

    def update(self, dt):
        moving = False
        if self._version != self.app.data_version and not self.busy:
            self.run()
            moving = True
        target = max(0, self.rec_idx - 3) * (CARD_W + 18)
        if abs(target - self.rec_scroll) > 0.5:
            self.rec_scroll += (target - self.rec_scroll) * min(1.0, dt * 14)
            moving = True
        else:
            self.rec_scroll = float(target)
        # o destaque troca sozinho a cada 8 s enquanto o foco está em outra linha
        if self.featured and self.row != 0:
            self._auto_t += dt
            if self._auto_t > 8:
                self._auto_t = 0
                self.feat_idx = (self.feat_idx + 1) % len(self.featured)
                moving = True
        return moving

    def _open(self, result):
        from .game_screen import GameScreen
        self.app.push(GameScreen(self.app, result))

    def on_action(self, action):
        folders = self.app.platforms.ordered()
        rows = [0] + ([1] if self.recent else []) + [2]
        if action in ("up", "down"):
            i = rows.index(self.row) if self.row in rows else 0
            ni = i + (1 if action == "down" else -1)
            if 0 <= ni < len(rows):
                self.row = rows[ni]
                self._auto_t = 0
                return True
            return False
        if self.row == 0 and self.featured:
            if action in ("left", "right"):
                self.feat_idx = (self.feat_idx + (1 if action == "right" else -1)) % len(self.featured)
            elif action == "a":
                self._open(self.featured[self.feat_idx])
            else:
                return False
            return True
        if self.row == 1 and self.recent:
            if action == "left":
                self.rec_idx = max(0, self.rec_idx - 1)
            elif action == "right":
                self.rec_idx = min(len(self.recent) - 1, self.rec_idx + 1)
            elif action == "a":
                self._open(self.recent[self.rec_idx])
            else:
                return False
            return True
        if self.row == 2:
            if action == "left":
                self.plat_idx = (self.plat_idx - 1) % len(folders)
            elif action == "right":
                self.plat_idx = (self.plat_idx + 1) % len(folders)
            elif action == "a":
                from .platforms_screen import PlatformsScreen
                scr = PlatformsScreen(self.app)
                scr.sel = self.plat_idx
                self.app.push(scr)
            else:
                return False
            return True
        return False

    # ------------------------------------------------------------ desenho
    def _draw_hero(self, g, x, y, w, h):
        focused = self.row == 0
        g.rrect(x, y, w, h, 18, T.PANEL)
        if not self.featured:
            g.gradient_v(x + 2, y + 2, w - 4, h - 4, T.a(T.ACCENT, 60), T.a(T.ACCENT2, 10))
            g.text(_("BEM-VINDO AO"), x + 36, y + 40, T.FONT_PIXEL, 16, T.ACCENT2)
            g.text("RETROHUB", x + 36, y + 72, T.FONT_PIXEL, 40, T.TEXT)
            msg = _("Carregando destaques…") if self.busy else \
                _("Sincronize uma fonte na aba Fontes para ver jogos aqui.")
            g.text(msg, x + 36, y + 140, T.FONT_BODY, 20, T.MUTED)
            return
        r = self.featured[self.feat_idx]
        shots = r.extra.get("screenshots") or []
        g.push_clip(x, y, w, h)
        im = self.app.images.get(shots[0]) if shots else None
        if im is not None:
            g.image(im, x + w - 520, y, 520, h, fit="cover", alpha=255)
        g.pop_clip()
        # degradê da esquerda para a direita sobre a imagem
        for i in range(12):
            a = int(255 * (1 - i / 12.0))
            g.rect(x + w - 520 + i * 22, y, 22, h, T.a(T.PANEL, a))
        g.rect(x + 14, y, w - 520 - 14, h, T.PANEL)
        cards.cover(g, self.app, r, x + 20, y + 20, 150, h - 40, radius=12)
        tx = x + 192
        g.text(_("EM DESTAQUE"), tx, y + 26, T.FONT_PIXEL, 12, T.ACCENT2)
        g.text(r.title, tx, y + 50, T.FONT_BOLD, 30, T.TEXT, max_w=w - 230)
        px = tx + cards.platform_tag(g, tx, y + 96, r.platform, h=24) + 10
        meta = " · ".join(s for s in (r.extra.get("developer"), r.extra.get("year")) if s)
        g.text(meta, px, y + 108, T.FONT_SEMI, 16, T.MUTED, valign="middle", max_w=w - px + x - 40)
        ly = y + 132
        for line in g.wrap(r.extra.get("description") or "", T.FONT_BODY, 16, 400)[:3]:
            g.text(line, tx, ly, T.FONT_BODY, 16, T.TEXT)
            ly += 21
        # paginação
        dx = x + w - 24 - len(self.featured) * 18
        for i in range(len(self.featured)):
            g.rrect(dx + i * 18, y + h - 22, 10 if i != self.feat_idx else 14, 8, 4,
                    T.ACCENT if i == self.feat_idx else (255, 255, 255, 90))
        if focused:
            g.rrect_outline(x, y, w, h, 18, 3, T.ACCENT)

    def draw(self, g, x, y, w, h):
        self._draw_hero(g, x, y, w, 228)
        # recentes
        ry = y + 244
        g.text(_("Adicionados recentemente"), x + 4, ry, T.FONT_SEMI, 21, T.TEXT)
        stage = _("ETAPA %d DE 7") % STAGE
        g.text(stage, x + w - 4, ry + 4, T.FONT_PIXEL, 10, T.DIM, align="right")
        cy = ry + 38
        if self.recent:
            g.push_clip(x - 8, cy - 8, w + 16, CARD_H + 16)
            for i, r in enumerate(self.recent):
                cx = x + i * (CARD_W + 18) - int(self.rec_scroll)
                if cx > x + w or cx + CARD_W < x - 8:
                    continue
                cards.game_card(g, self.app, r, cx, cy, CARD_W, CARD_H,
                                selected=(self.row == 1 and i == self.rec_idx))
            g.pop_clip()
        else:
            g.text(_("Nenhum jogo ainda."), x + 4, cy + 20, T.FONT_BODY, 18, T.DIM)
        # plataformas
        py = cy + CARD_H + 18
        reg = self.app.platforms
        folders = reg.ordered()
        g.text(_("Seu console"), x + 4, py, T.FONT_SEMI, 18, T.TEXT)
        g.text(_("%d de %d plataformas") % (reg.found_count(), len(folders)), x + 140, py + 2, T.FONT_BODY, 15,
               T.MUTED)
        chip_y = py + 28
        cw = (w - 11 * 6) // 12
        for i, pf in enumerate(folders):
            cx = x + i * (cw + 6)
            sel = self.row == 2 and i == self.plat_idx
            c = pf.platform.color
            g.rrect(cx, chip_y, cw, 34, 8, (c[0], c[1], c[2], 255 if pf.exists else 70))
            light = (c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114) > 150
            g.text(pf.platform.short, cx + cw // 2, chip_y + 17, T.FONT_BOLD, 14,
                   (20, 14, 38, 255) if light else (255, 255, 255, 255), align="center", valign="middle")
            if sel:
                g.rrect_outline(cx - 3, chip_y - 3, cw + 6, 40, 10, 3, T.ACCENT)

    def hints(self):
        if self.row == 2:
            return [("A", _("Pastas")), ("ESQ/DIR", _("Plataforma"))]
        return [("A", _("Ver jogo")), ("ESQ/DIR", _("Navegar"))]
