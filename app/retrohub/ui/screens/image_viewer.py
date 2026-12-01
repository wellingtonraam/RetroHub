"""Visualizador de imagens em tela cheia (abre com SELECT em Explorar e na página do jogo)."""
from ...i18n import _
from . import Screen
from .. import theme as T


class ImageViewer(Screen):
    def __init__(self, app, images, index=0, title=""):
        Screen.__init__(self, app)
        self.images = images
        self.idx = max(0, min(index, len(images) - 1)) if images else 0
        self.title = title

    def on_action(self, action):
        n = len(self.images)
        if action in ("b", "a", "select_tap"):
            self.app.pop()
        elif action in ("left", "l1") and n:
            self.idx = (self.idx - 1) % n
        elif action in ("right", "r1") and n:
            self.idx = (self.idx + 1) % n
        else:
            return False
        return True

    def draw(self, g):
        g.rect(0, 0, T.W, T.H, (0, 0, 0, 255))
        area_h = T.H - T.FOOTER_H
        if not self.images:
            g.text(_("Nenhuma imagem disponível."), T.W // 2, area_h // 2, T.FONT_SEMI, 22, T.MUTED,
                   align="center", valign="middle")
            return
        urls = self.images[self.idx]
        im = self.app.images.get(urls)
        if im is not None:
            g.image(im, 0, 0, T.W, area_h, fit="contain")
        elif self.app.images.is_missing(urls):
            g.text(_("Imagem indisponível."), T.W // 2, area_h // 2, T.FONT_SEMI, 22, T.MUTED,
                   align="center", valign="middle")
        else:
            g.text(_("Carregando…"), T.W // 2, area_h // 2, T.FONT_SEMI, 22, T.MUTED, align="center", valign="middle")
        # pré-carrega as vizinhas
        n = len(self.images)
        if n > 1:
            self.app.images.get(self.images[(self.idx + 1) % n])
            self.app.images.get(self.images[(self.idx - 1) % n])
        # título e contador sobre a imagem
        g.rect(0, 0, T.W, 44, (0, 0, 0, 150))
        g.text(self.title, 20, 22, T.FONT_SEMI, 18, T.TEXT, valign="middle", max_w=T.W - 160)
        if n > 1:
            g.text("%d / %d" % (self.idx + 1, n), T.W - 20, 22, T.FONT_BOLD, 18, T.ACCENT2,
                   align="right", valign="middle")

    def hints(self):
        if len(self.images) > 1:
            return [("ESQ/DIR", _("Trocar imagem")), ("B", _("Fechar"))]
        return [("B", _("Fechar"))]
