"""Tela principal: barra superior, abas e painéis.

Abas que dependem de etapas futuras mostram o que chega em cada etapa (sem
dados falsos).
"""
from ...i18n import _
import time

from . import Panel, Screen
from .controller import ControllerWizard, InputTest
from .downloads_panel import DownloadsPanel
from .explore_panel import ExplorePanel
from .home_panel import HomePanel
from .search_panel import SearchPanel
from .sources_panel import SourcesPanel
from .sysinfo_screen import SystemInfoScreen
from .. import theme as T
from .. import widgets as W
from ... import STAGE, VERSION, sysinfo

ROADMAP = [
    (1, "Esqueleto: tela, controles, teclado virtual"),
    (2, "Plataformas e pastas de ROMs"),
    (3, "Fontes e pesquisa unificada"),
    (4, "Catálogo, capas e página do jogo"),
    (5, "Downloads com progresso e retomada"),
    (6, "Extração e instalação automática"),
    (7, "Acabamento visual"),
]


class SoonPanel(Panel):
    def __init__(self, screen, title, message, stage):
        Panel.__init__(self, screen)
        self.title = title
        self.message = message
        self.stage = stage

    def draw(self, g, x, y, w, h):
        W.empty_state(g, x, y, w, h, self.title, self.message, badge=_("ETAPA %d") % self.stage)


class SettingsPanel(Panel):
    def __init__(self, screen):
        Panel.__init__(self, screen)
        self.menu = W.ListMenu([
            {"label": _("Configurar controle"), "action": self._wizard},
            {"label": _("Teste de controle"), "action": lambda: self.app.push(InputTest(self.app))},
            {"label": _("Informações do sistema"), "action": lambda: self.app.push(SystemInfoScreen(self.app))},
            {"label": _("Pastas de ROMs"), "action": self._platforms},
            {"label": "Idioma / Language", "detail": self._lang_label(), "action": self._language},
            {"label": _("Tema"), "detail": T.THEMES[T.CURRENT]["label"], "action": self._theme},
            {"label": _("Cache de imagens"), "action": self._cache_menu},
            {"label": _("Instalação automática"), "detail": self._auto_label(), "action": self._toggle_auto},
            {"label": _("Arquivos compactados (.zip/.7z)"), "detail": _("por plataforma"), "action": self._extract},
            {"label": _("Sobre"), "detail": _("RetroHub %s") % VERSION,
             "action": lambda: self.app.toast(_("RetroHub %s · %s") % (VERSION, self.app.env.mode_label))},
            {"label": _("Sair do RetroHub"), "action": self.app.confirm_quit},
        ])

    def _lang_label(self):
        from ... import i18n
        return dict(i18n.LANGUAGES).get(i18n.current(), "")

    def _language(self):
        from .language_screen import LanguageScreen
        self.app.push(LanguageScreen(self.app))

    def _theme(self):
        order = T.ORDER
        nxt = order[(order.index(T.CURRENT) + 1) % len(order)]
        self.app.set_theme(nxt)
        for it in self.menu.items:
            if it["label"] == _("Tema"):
                it["detail"] = T.THEMES[nxt]["label"]
        self.app.toast(_("Tema: %s") % T.THEMES[nxt]["label"])

    def _extract(self):
        from .extract_policy import ExtractPolicyScreen
        self.app.push(ExtractPolicyScreen(self.app))

    def _auto_label(self):
        return "ligada" if self.app.config.get("auto_install", True) else "desligada"

    def _toggle_auto(self):
        on = not self.app.config.get("auto_install", True)
        self.app.config.set("auto_install", on)
        for it in self.menu.items:
            if it["label"] == _("Instalação automática"):
                it["detail"] = self._auto_label()
        self.app.toast(_("Instalação automática %s") % self._auto_label())

    def _cache_menu(self):
        from .dialog import ActionMenu, ConfirmDialog
        used, n = self.app.images.disk_usage()
        limit = self.app.config.get("image_cache_mb", 300)

        def set_limit(mb):
            self.app.config.set("image_cache_mb", mb)
            self.app.images.set_limit(mb)
            self.app.toast(_("Limite do cache: %d MB") % mb)

        def clear():
            removed = self.app.images.clear_disk()
            self.app.images.clear_memory()
            self.app.toast(_("Cache limpo (%d arquivos)") % removed)
        opts = [(_("Limpar cache de imagens"), lambda: self.app.push(ConfirmDialog(
            self.app, _("Limpar cache?"), _("As capas serão baixadas de novo quando aparecerem."), clear,
            yes=_("Limpar"))))]
        for mb in (100, 300, 600):
            if mb != limit:
                opts.append((_("Limitar a %d MB") % mb, lambda mb=mb: set_limit(mb)))
        self.app.push(ActionMenu(self.app, _("Cache de imagens"), opts, info=[
            (_("Em uso"), _("%.1f MB em %d imagens") % (used / 1048576.0, n)),
            (_("Limite"), "%d MB" % limit),
            (_("Local"), self.app.images.dir),
        ]))

    def _platforms(self):
        from .platforms_screen import PlatformsScreen
        self.app.push(PlatformsScreen(self.app))

    def _wizard(self):
        devs = list(self.app.input.devices.values())
        if not devs:
            self.app.toast(_("Nenhum controle detectado."))
            return
        self.app.push(ControllerWizard(self.app, devs[0]))

    def on_action(self, action):
        return self.menu.on_action(action)

    def draw(self, g, x, y, w, h):
        W.panel(g, x, y, w, h)
        self.menu.draw(g, x + 12, y + 12, w - 24, h - 24)

    def hints(self):
        return [("A", _("Abrir"))]


class MainScreen(Screen):
    def __init__(self, app):
        Screen.__init__(self, app)
        self.tabs = [
            (_("Início"), HomePanel(self)),
            (_("Explorar"), ExplorePanel(self)),
            (_("Pesquisa"), SearchPanel(self)),
            (_("Downloads"), DownloadsPanel(self)),
            (_("Fontes"), SourcesPanel(self)),
            (_("Ajustes"), SettingsPanel(self)),
        ]
        self.tab = 0
        self.indicator_x = None
        self.status = ("", None, False, None)
        self.status_next = 0

    @property
    def panel(self):
        return self.tabs[self.tab][1]

    def select_tab(self, idx):
        self.tab = idx
        self.panel.on_show()

    def on_action(self, action):
        if action in ("l1", "r1"):
            self.select_tab((self.tab + (1 if action == "r1" else -1)) % len(self.tabs))
            return True
        if self.panel.on_action(action):
            return True
        if action == "b" and self.tab != 0:
            self.select_tab(0)
            return True
        if action == "b":
            self.app.confirm_quit()
            return True
        return False

    def update(self, dt):
        animating = bool(self.panel.update(dt))
        target = self._tab_rects[self.tab][0] if getattr(self, "_tab_rects", None) else None
        if target is not None:
            if self.indicator_x is None:
                self.indicator_x = float(target)
            diff = target - self.indicator_x
            if abs(diff) > 0.5:
                self.indicator_x += diff * min(1.0, dt * 18)
                animating = True
            else:
                self.indicator_x = float(target)
        now = time.monotonic()
        if now >= self.status_next:
            self.status_next = now + 5
            bat, charging = sysinfo.battery()
            new = (time.strftime("%H:%M"), bat, charging, sysinfo.network_up())
            if new != self.status:
                self.status = new
                animating = True
        return animating

    def _draw_topbar(self, g):
        g.text("RETROHUB", T.MARGIN, 22, T.FONT_PIXEL, 22, T.TEXT)
        g.rect(T.MARGIN, 52, 64, 3, T.ACCENT)
        g.rect(T.MARGIN + 64, 52, 40, 3, T.ACCENT2)
        clock, bat, charging, net = self.status
        x = T.W - T.MARGIN
        if bat is not None:
            label = "%d%%%s" % (bat, "+" if charging else "")
            tw, __ = g.measure(label, T.FONT_SEMI, 20)
            x -= tw
            g.text(label, x, 32, T.FONT_SEMI, 20, T.ERR if bat < 15 and not charging else T.TEXT, valign="middle")
            x -= 20
        if clock:
            tw, __ = g.measure(clock, T.FONT_BOLD, 22)
            x -= tw
            g.text(clock, x, 32, T.FONT_BOLD, 22, T.TEXT, valign="middle")
            x -= 20
        if net is not None:
            label = "ONLINE" if net else "OFFLINE"
            tw, __ = g.measure(label, T.FONT_SEMI, 16)
            x -= tw + 20
            g.rrect(x, 18, tw + 20, 28, 14, T.PANEL_HI)
            g.text(label, x + 10, 32, T.FONT_SEMI, 16, T.OK if net else T.MUTED, valign="middle")
            x -= 16
        active, frac = self.app.downloads.overall_progress()
        if active:
            label = (_("BAIXANDO %d%%") % int(frac * 100)) if frac is not None else ("%d NA FILA" % active)
            tw, __ = g.measure(label, T.FONT_SEMI, 16)
            x -= tw + 20
            g.rrect(x, 18, tw + 20, 28, 14, T.a(T.ACCENT2, 50))
            g.text(label, x + 10, 32, T.FONT_SEMI, 16, T.ACCENT2, valign="middle")
            x -= 16
        if not self.app.env.is_device:
            tw, __ = g.measure("SIMULADOR", T.FONT_SEMI, 16)
            x -= tw + 20
            g.rrect(x, 18, tw + 20, 28, 14, T.a(T.WARN, 50))
            g.text("SIMULADOR", x + 10, 32, T.FONT_SEMI, 16, T.WARN, valign="middle")

    def _draw_tabs(self, g):
        y = T.TABBAR_Y
        total = sum(g.measure(t, T.FONT_SEMI, 22)[0] + 44 for t, __ in self.tabs) + 8 * (len(self.tabs) - 1)
        x = (T.W - total) // 2
        lw = W.glyph_width(g, "L1")
        W.button_glyph(g, T.MARGIN, y + 12, "L1")
        W.button_glyph(g, T.W - T.MARGIN - lw, y + 12, "R1")
        rects = []
        for i, (title, __) in enumerate(self.tabs):
            tw, __ = g.measure(title, T.FONT_SEMI, 22)
            rects.append((x, tw + 44))
            x += tw + 44 + 8
        self._tab_rects = rects
        ix = self.indicator_x if self.indicator_x is not None else rects[self.tab][0]
        iw = rects[self.tab][1]
        g.rrect(ix, y + 6, iw, 40, 20, T.ACCENT)
        for i, (title, __) in enumerate(self.tabs):
            tx, tw = rects[i]
            sel = i == self.tab
            g.text(title, tx + tw // 2, y + 26, T.FONT_SEMI, 22,
                   T.ON_ACCENT if sel else T.MUTED, align="center", valign="middle")

    def draw(self, g):
        g.backdrop()
        self._draw_topbar(g)
        self._draw_tabs(g)
        self.panel.draw(g, T.MARGIN, T.CONTENT_Y, T.W - 2 * T.MARGIN, T.CONTENT_H)

    def hints(self):
        return self.panel.hints() + [("B", _("Voltar") if self.tab else _("Sair")), ("L1/R1", _("Abas"))]
