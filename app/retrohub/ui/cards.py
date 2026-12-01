"""Cartões de jogo com capa (usados em Início, Explorar e Pesquisa)."""
from ..i18n import _
from . import theme as T
from ..catalog import cover_urls
from ..platforms import BY_ID


def covers_of(result):
    urls = getattr(result, "_covers", None)
    if not urls:
        urls = result._covers = cover_urls(result)
    return urls


def cover(g, app, result, x, y, w, h, radius=10, fit="contain", bg=None):
    """Área de capa: imagem se pronta; senão um marcador com a plataforma."""
    g.rrect(x, y, w, h, radius, bg or T.SUNKEN)
    urls = covers_of(result)
    im = app.images.get(urls) if urls else None
    if im is not None:
        g.push_clip(x, y, w, h)
        g.image(im, x, y, w, h, fit=fit)
        g.pop_clip()
        return True
    p = BY_ID.get(result.platform)
    label = p.short if p else "?"
    color = p.color if p else T.DIM
    g.text(label, x + w // 2, y + h // 2 - 8, T.FONT_PIXEL, 14 if w > 80 else 10,
           (color[0], color[1], color[2], 160), align="center", valign="middle")
    if urls and not app.images.is_missing(urls):
        g.text(_("carregando…"), x + w // 2, y + h // 2 + 18, T.FONT_BODY, 13, T.DIM, align="center", valign="middle")
    return False


def platform_tag(g, x, y, pid, h=22):
    p = BY_ID.get(pid)
    if not p:
        return 0
    c = p.color
    tw, __ = g.measure(p.short, T.FONT_BOLD, 13)
    w = tw + 14
    g.rrect(x, y, w, h, 6, c)
    light = (c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114) > 150
    g.text(p.short, x + w // 2, y + h // 2, T.FONT_BOLD, 13,
           (20, 14, 38, 255) if light else (255, 255, 255, 255), align="center", valign="middle")
    return w


def game_card(g, app, result, x, y, w, h, selected=False):
    img_h = h - 62
    if selected:
        g.rrect_outline(x - 10, y - 10, w + 20, h + 20, 20, 4, T.a(T.ACCENT, 50))
        g.rrect(x - 6, y - 6, w + 12, h + 12, 16, T.PANEL_HI)
        g.rrect_outline(x - 6, y - 6, w + 12, h + 12, 16, 3, T.ACCENT)
    cover(g, app, result, x, y, w, img_h)
    g.text(result.title, x + 2, y + img_h + 8, T.FONT_SEMI, 17, T.TEXT if selected else T.TEXT,
           max_w=w - 4)
    tw = platform_tag(g, x + 2, y + img_h + 34, result.platform, h=20)
    meta = result.extra.get("year") or ""
    genres = result.genres
    if genres:
        meta = (meta + " · " if meta else "") + genres[0]
    if meta:
        g.text(meta, x + tw + 10, y + img_h + 44, T.FONT_BODY, 14, T.MUTED, valign="middle", max_w=w - tw - 12)
