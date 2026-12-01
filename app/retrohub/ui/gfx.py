"""Camada fina sobre o SDL2 Renderer.

Tudo é desenhado na GPU (texturas + retângulos). Texto é renderizado em branco
uma única vez por (fonte, tamanho, texto) e colorido via color mod, com cache LRU.
Cantos arredondados usam texturas de círculo geradas uma vez por raio.
"""
from ..i18n import _, tr
import ctypes
import logging
import os
from collections import OrderedDict

import sdl2
import sdl2.sdlttf as ttf

log = logging.getLogger("retrohub.gfx")

TEXT_CACHE_MAX = 400


class Gfx(object):
    def __init__(self, renderer, w, h, fonts_dir):
        self.r = renderer
        self.w = w
        self.h = h
        self.fonts_dir = fonts_dir
        self._fonts = {}
        self._text = OrderedDict()
        self._circles = {}
        self._grad = {}
        self._clip_stack = []
        sdl2.SDL_SetRenderDrawBlendMode(self.r, sdl2.SDL_BLENDMODE_BLEND)

    # ---------------------------------------------------------------- fonts
    def font(self, name, size):
        key = (name, size)
        f = self._fonts.get(key)
        if f is None:
            path = os.path.join(self.fonts_dir, name)
            f = ttf.TTF_OpenFont(path.encode("utf-8"), size)
            if not f:
                raise RuntimeError(_("fonte %s: %s") % (path, ttf.TTF_GetError()))
            self._fonts[key] = f
        return f

    def measure(self, text, font, size):
        text = tr(text)
        if not text:
            return 0, ttf.TTF_FontHeight(self.font(font, size))
        w, h = ctypes.c_int(), ctypes.c_int()
        ttf.TTF_SizeUTF8(self.font(font, size), text.encode("utf-8"), ctypes.byref(w), ctypes.byref(h))
        return w.value, h.value

    def ellipsize(self, text, font, size, max_w):
        if self.measure(text, font, size)[0] <= max_w:
            return text
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if self.measure(text[:mid].rstrip() + "…", font, size)[0] <= max_w:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo].rstrip() + "…"

    def ellipsize_start(self, text, font, size, max_w):
        """Corta o começo (útil para caminhos: o final é a parte importante)."""
        if self.measure(text, font, size)[0] <= max_w:
            return text
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi) // 2
            if self.measure("…" + text[mid:], font, size)[0] <= max_w:
                hi = mid
            else:
                lo = mid + 1
        return "…" + text[lo:]

    def wrap(self, text, font, size, max_w):
        text = tr(text)
        lines = []
        for para in text.split("\n"):
            words = para.split(" ")
            cur = ""
            for wd in words:
                trial = wd if not cur else cur + " " + wd
                if self.measure(trial, font, size)[0] <= max_w or not cur:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = wd
            lines.append(cur)
        return lines

    def _text_tex(self, text, font, size):
        key = (font, size, text)
        entry = self._text.get(key)
        if entry is not None:
            self._text.move_to_end(key)
            return entry
        surf = ttf.TTF_RenderUTF8_Blended(self.font(font, size), text.encode("utf-8"),
                                          sdl2.SDL_Color(255, 255, 255, 255))
        if not surf:
            return None
        tex = sdl2.SDL_CreateTextureFromSurface(self.r, surf)
        entry = (tex, surf.contents.w, surf.contents.h)
        sdl2.SDL_FreeSurface(surf)
        self._text[key] = entry
        if len(self._text) > TEXT_CACHE_MAX:
            __, old = self._text.popitem(last=False)
            sdl2.SDL_DestroyTexture(old[0])
        return entry

    def text(self, text, x, y, font, size, color, align="left", max_w=None, valign="top", cut="end"):
        """Desenha texto e retorna a largura desenhada. cut="start" corta o começo."""
        if not text:
            return 0
        text = tr(text)
        if max_w is not None:
            if cut == "start":
                text = self.ellipsize_start(text, font, size, max_w)
            else:
                text = self.ellipsize(text, font, size, max_w)
        entry = self._text_tex(text, font, size)
        if entry is None:
            return 0
        tex, w, h = entry
        if align == "center":
            x -= w // 2
        elif align == "right":
            x -= w
        if valign == "middle":
            y -= h // 2
        sdl2.SDL_SetTextureColorMod(tex, color[0], color[1], color[2])
        sdl2.SDL_SetTextureAlphaMod(tex, color[3] if len(color) > 3 else 255)
        sdl2.SDL_RenderCopy(self.r, tex, None, sdl2.SDL_Rect(int(x), int(y), w, h))
        return w

    # ---------------------------------------------------------------- shapes
    def _set(self, c):
        sdl2.SDL_SetRenderDrawColor(self.r, c[0], c[1], c[2], c[3] if len(c) > 3 else 255)

    def rect(self, x, y, w, h, c):
        if w <= 0 or h <= 0:
            return
        self._set(c)
        sdl2.SDL_RenderFillRect(self.r, sdl2.SDL_Rect(int(x), int(y), int(w), int(h)))

    def clear(self, c):
        self._set(c)
        sdl2.SDL_RenderClear(self.r)

    def _circle_tex(self, radius, thickness=0):
        key = (radius, thickness)
        tex = self._circles.get(key)
        if tex is not None:
            return tex
        size = radius * 2
        surf = sdl2.SDL_CreateRGBSurfaceWithFormat(0, size, size, 32, sdl2.SDL_PIXELFORMAT_ARGB8888)
        pitch = surf.contents.pitch // 4
        pixels = ctypes.cast(surf.contents.pixels, ctypes.POINTER(ctypes.c_uint32))
        inner = radius - thickness
        for j in range(size):
            for i in range(size):
                dx = i + 0.5 - radius
                dy = j + 0.5 - radius
                d = (dx * dx + dy * dy) ** 0.5
                a = min(1.0, max(0.0, radius - d + 0.5))
                if thickness:
                    a -= min(1.0, max(0.0, inner - d + 0.5))
                pixels[j * pitch + i] = (int(a * 255) << 24) | 0x00FFFFFF
        tex = sdl2.SDL_CreateTextureFromSurface(self.r, surf)
        sdl2.SDL_SetTextureBlendMode(tex, sdl2.SDL_BLENDMODE_BLEND)
        sdl2.SDL_FreeSurface(surf)
        self._circles[key] = tex
        return tex

    def _corners(self, tex, x, y, w, h, r, c):
        sdl2.SDL_SetTextureColorMod(tex, c[0], c[1], c[2])
        sdl2.SDL_SetTextureAlphaMod(tex, c[3] if len(c) > 3 else 255)
        R = sdl2.SDL_Rect
        cp = sdl2.SDL_RenderCopy
        cp(self.r, tex, R(0, 0, r, r), R(x, y, r, r))
        cp(self.r, tex, R(r, 0, r, r), R(x + w - r, y, r, r))
        cp(self.r, tex, R(0, r, r, r), R(x, y + h - r, r, r))
        cp(self.r, tex, R(r, r, r, r), R(x + w - r, y + h - r, r, r))

    def rrect(self, x, y, w, h, radius, c):
        x, y, w, h = int(x), int(y), int(w), int(h)
        r = int(min(radius, w // 2, h // 2))
        if r <= 0:
            return self.rect(x, y, w, h, c)
        self._corners(self._circle_tex(r), x, y, w, h, r, c)
        self.rect(x + r, y, w - 2 * r, r, c)
        self.rect(x, y + r, w, h - 2 * r, c)
        self.rect(x + r, y + h - r, w - 2 * r, r, c)

    def rrect_outline(self, x, y, w, h, radius, thickness, c):
        x, y, w, h = int(x), int(y), int(w), int(h)
        r = int(min(radius, w // 2, h // 2))
        t = thickness
        if r <= t:
            self.rect(x, y, w, t, c)
            self.rect(x, y + h - t, w, t, c)
            self.rect(x, y + t, t, h - 2 * t, c)
            self.rect(x + w - t, y + t, t, h - 2 * t, c)
            return
        self._corners(self._circle_tex(r, t), x, y, w, h, r, c)
        self.rect(x + r, y, w - 2 * r, t, c)
        self.rect(x + r, y + h - t, w - 2 * r, t, c)
        self.rect(x, y + r, t, h - 2 * r, c)
        self.rect(x + w - t, y + r, t, h - 2 * r, c)

    def gradient_v(self, x, y, w, h, top, bottom):
        """Gradiente vertical: textura 1x64 gerada uma vez e esticada."""
        key = (tuple(top), tuple(bottom))
        tex = self._grad.get(key)
        if tex is None:
            n = 64
            surf = sdl2.SDL_CreateRGBSurfaceWithFormat(0, 1, n, 32, sdl2.SDL_PIXELFORMAT_ARGB8888)
            pitch = surf.contents.pitch // 4
            px = ctypes.cast(surf.contents.pixels, ctypes.POINTER(ctypes.c_uint32))
            for j in range(n):
                t = j / float(n - 1)
                comp = [int(top[k] + (bottom[k] - top[k]) * t) for k in range(4)]
                px[j * pitch] = (comp[3] << 24) | (comp[0] << 16) | (comp[1] << 8) | comp[2]
            tex = sdl2.SDL_CreateTextureFromSurface(self.r, surf)
            sdl2.SDL_SetTextureBlendMode(tex, sdl2.SDL_BLENDMODE_BLEND)
            sdl2.SDL_FreeSurface(surf)
            self._grad[key] = tex
        sdl2.SDL_RenderCopy(self.r, tex, None, sdl2.SDL_Rect(int(x), int(y), int(w), int(h)))

    # ---------------------------------------------------------------- fundo do tema
    def backdrop(self):
        """Fundo da tela no tema atual: degradê + textura (linhas ou ondas).

        É desenhado uma vez numa textura (render target) por tema e depois só copiado.
        """
        from . import theme as T
        if not hasattr(self, "_backdrops"):
            self._backdrops = {}
        tex = self._backdrops.get(T.CURRENT)
        if tex is None:
            tex = self._make_backdrop(T) or False
            self._backdrops[T.CURRENT] = tex
        if tex:
            sdl2.SDL_RenderCopy(self.r, tex, None, sdl2.SDL_Rect(0, 0, self.w, self.h))
        else:
            self._draw_backdrop(T)

    def _make_backdrop(self, T):
        try:
            if not sdl2.SDL_RenderTargetSupported(self.r):
                return None
            tex = sdl2.SDL_CreateTexture(self.r, sdl2.SDL_PIXELFORMAT_ARGB8888, sdl2.SDL_TEXTUREACCESS_TARGET,
                                         self.w, self.h)
            if not tex:
                return None
            sdl2.SDL_SetRenderTarget(self.r, tex)
            self._draw_backdrop(T)
            sdl2.SDL_SetRenderTarget(self.r, None)
            return tex
        except Exception:
            log.warning("render target indisponível; fundo desenhado direto")
            return None

    def _draw_backdrop(self, T):
        self.gradient_v(0, 0, self.w, self.h, T.BG_TOP, T.BG_BOTTOM)
        c = T.PATTERN_COLOR
        if T.PATTERN == "lines":
            # duas famílias de linhas diagonais finas (118° e 28°)
            self._set(c)
            for x in range(-420, self.w + 420, 53):
                sdl2.SDL_RenderDrawLine(self.r, x, 0, x - 408, self.h)
            self._set((c[0], c[1], c[2], c[3] // 2))
            for y in range(-1500, self.h, 100):
                sdl2.SDL_RenderDrawLine(self.r, 0, y, self.w, y + 545)
        elif T.PATTERN == "waves":
            # ondas suaves (curvas de Bézier) na parte de baixo da tela
            paths = [
                ((0, 520), (300, 430), (520, 610), (820, 540), (1350, 430), (1600, 500), 0.55, 3),
                ((0, 560), (260, 500), (560, 650), (860, 580), (1380, 470), (1600, 540), 0.30, 2),
                ((0, 600), (340, 560), (600, 690), (900, 620), (1400, 520), (1600, 590), 0.22, 2),
                ((0, 470), (380, 420), (640, 560), (940, 500), (1420, 410), (1600, 450), 0.18, 1),
            ]
            scale = max(self.w / 1600.0, self.h / 900.0)
            ox = (self.w - 1600 * scale) / 2.0
            oy = (self.h - 900 * scale) / 2.0

            def bez(p0, p1, p2, p3, n=40):
                pts = []
                for i in range(n + 1):
                    t = i / float(n)
                    u = 1 - t
                    x = u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0]
                    y = u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]
                    pts.append((ox + x * scale, oy + y * scale))
                return pts
            for p0, c1, c2, p1, c4, p2, opacity, width in paths:
                refl = (2 * p1[0] - c2[0], 2 * p1[1] - c2[1])       # comando "S" do SVG
                pts = bez(p0, c1, c2, p1) + bez(p1, refl, c4, p2)[1:]
                self._set((c[0], c[1], c[2], int(255 * opacity * 0.6)))
                for dy in range(width):
                    for i in range(len(pts) - 1):
                        sdl2.SDL_RenderDrawLine(self.r, int(pts[i][0]), int(pts[i][1]) + dy,
                                                int(pts[i + 1][0]), int(pts[i + 1][1]) + dy)

    # ---------------------------------------------------------------- imagens
    def image(self, im, x, y, w, h, fit="contain", alpha=255, tint=None):
        """Desenha uma images.Image no retângulo. fit: contain (inteira) | cover (preenche e corta)."""
        if im is None or w <= 0 or h <= 0:
            return
        iw, ih = im.w, im.h
        src = None
        if fit == "cover":
            scale = max(w / float(iw), h / float(ih))
            sw, sh = int(w / scale), int(h / scale)
            src = sdl2.SDL_Rect((iw - sw) // 2, (ih - sh) // 2, sw, sh)
            dst = sdl2.SDL_Rect(int(x), int(y), int(w), int(h))
        else:
            scale = min(w / float(iw), h / float(ih))
            if im.pixel and scale >= 1:
                scale = float(int(scale))      # pixel art: escala inteira fica nítida
            dw, dh = int(iw * scale), int(ih * scale)
            dst = sdl2.SDL_Rect(int(x + (w - dw) // 2), int(y + (h - dh) // 2), dw, dh)
        t = tint or (255, 255, 255)
        sdl2.SDL_SetTextureColorMod(im.tex, t[0], t[1], t[2])
        sdl2.SDL_SetTextureAlphaMod(im.tex, alpha)
        sdl2.SDL_SetTextureBlendMode(im.tex, sdl2.SDL_BLENDMODE_BLEND)
        sdl2.SDL_RenderCopy(self.r, im.tex, src, dst)

    # ---------------------------------------------------------------- clipping
    def push_clip(self, x, y, w, h):
        self._clip_stack.append((x, y, w, h))
        sdl2.SDL_RenderSetClipRect(self.r, sdl2.SDL_Rect(int(x), int(y), int(w), int(h)))

    def pop_clip(self):
        self._clip_stack.pop()
        if self._clip_stack:
            x, y, w, h = self._clip_stack[-1]
            sdl2.SDL_RenderSetClipRect(self.r, sdl2.SDL_Rect(int(x), int(y), int(w), int(h)))
        else:
            sdl2.SDL_RenderSetClipRect(self.r, None)

    def destroy(self):
        for tex, __, __ in self._text.values():
            sdl2.SDL_DestroyTexture(tex)
        for tex in list(self._circles.values()) + list(self._grad.values()):
            sdl2.SDL_DestroyTexture(tex)
        for f in self._fonts.values():
            ttf.TTF_CloseFont(f)
        self._text.clear()
        self._circles.clear()
        self._grad.clear()
        self._fonts.clear()
