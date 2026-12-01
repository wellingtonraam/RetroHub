"""Componentes de desenho reutilizáveis."""
from . import theme as T

GLYPH_COLORS = {
    "A": (255, 92, 92, 255), "B": (255, 196, 61, 255),
    "X": (80, 160, 255, 255), "Y": (98, 222, 120, 255),
}


def glyph_width(g, label, h=28):
    return max(h, g.measure(label, T.FONT_BOLD, 16)[0] + 18)


def button_glyph(g, x, y, label, h=28):
    """Desenha o símbolo de um botão (ex.: A, B, START) e retorna a largura."""
    font, size = T.FONT_BOLD, 16
    w = glyph_width(g, label, h)
    color = GLYPH_COLORS.get(label, T.PANEL_HI)
    g.rrect(x, y, w, h, h // 2, color)
    g.text(label, x + w // 2, y + h // 2, font, size,
           (20, 14, 38, 255) if label in GLYPH_COLORS else T.TEXT, align="center", valign="middle")
    return w


def hints_bar(g, hints, y=None):
    """Barra de dicas de botões no rodapé, alinhada à direita."""
    if y is None:
        y = T.H - T.FOOTER_H
    g.rect(0, y, T.W, T.FOOTER_H, T.a(T.BG_BOTTOM, 235))
    g.rect(0, y, T.W, 1, T.LINE)
    x = T.W - T.MARGIN
    for label, text in reversed(hints):
        tw, _ = g.measure(text, T.FONT_SEMI, 18)
        x -= tw
        g.text(text, x, y + T.FOOTER_H // 2, T.FONT_SEMI, 18, T.MUTED, valign="middle")
        x -= 8
        x -= glyph_width(g, label)
        button_glyph(g, x, y + (T.FOOTER_H - 28) // 2, label)
        x -= 22


def panel(g, x, y, w, h, color=None, radius=T.RADIUS):
    # a cor padrão é lida na hora (o tema pode ter mudado)
    g.rrect(x, y, w, h, radius, color or T.PANEL)


def empty_state(g, x, y, w, h, title, message, badge=None):
    panel(g, x, y, w, h)
    cy = y + h // 2 - 70
    if badge:
        bw, _ = g.measure(badge, T.FONT_PIXEL, 12)
        g.rrect(x + w // 2 - bw // 2 - 14, cy - 8, bw + 28, 32, 16, T.PANEL_HI)
        g.text(badge, x + w // 2, cy + 8, T.FONT_PIXEL, 12, T.ACCENT2, align="center", valign="middle")
    g.text(title, x + w // 2, cy + 50, T.FONT_BOLD, 30, T.TEXT, align="center")
    lines = g.wrap(message, T.FONT_BODY, 20, w - 160)
    ly = cy + 100
    for line in lines:
        g.text(line, x + w // 2, ly, T.FONT_BODY, 20, T.MUTED, align="center")
        ly += 28


class ListMenu(object):
    """Lista vertical navegável com rolagem.

    items: lista de dicts {label, detail (opcional), action (callable), enabled}
    """

    def __init__(self, items, item_h=64):
        self.items = items
        self.sel = 0
        self.item_h = item_h
        self.scroll = 0

    def on_action(self, action):
        n = len(self.items)
        if not n:
            return False
        if action == "up":
            self.sel = (self.sel - 1) % n
            return True
        if action == "down":
            self.sel = (self.sel + 1) % n
            return True
        if action == "a":
            item = self.items[self.sel]
            if item.get("enabled", True) and item.get("action"):
                item["action"]()
            return True
        return False

    def draw(self, g, x, y, w, h, focused=True):
        visible = max(1, h // self.item_h)
        if self.sel < self.scroll:
            self.scroll = self.sel
        elif self.sel >= self.scroll + visible:
            self.scroll = self.sel - visible + 1
        g.push_clip(x, y, w, h)
        for i in range(self.scroll, min(len(self.items), self.scroll + visible)):
            item = self.items[i]
            iy = y + (i - self.scroll) * self.item_h
            selected = focused and i == self.sel
            enabled = item.get("enabled", True)
            if selected:
                g.rrect(x, iy + 4, w, self.item_h - 8, 12, T.PANEL_HI)
                g.rrect(x, iy + 4, 6, self.item_h - 8, 3, T.ACCENT)
            color = T.TEXT if enabled else T.DIM
            detail = item.get("detail")
            lw = g.text(item["label"], x + 24, iy + self.item_h // 2, T.FONT_SEMI, 22, color,
                        valign="middle", max_w=(w // 2) if detail else (w - 48))
            if detail:
                g.text(detail, x + w - 20, iy + self.item_h // 2, T.FONT_BODY, 18, T.MUTED,
                       align="right", valign="middle", max_w=w - lw - 84,
                       cut="start" if ("/" in detail or "\\" in detail) else "end")
        g.pop_clip()
