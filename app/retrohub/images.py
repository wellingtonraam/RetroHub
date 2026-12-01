"""Cache de imagens (capas, screenshots) em disco e em memória.

Fluxo:
1. A UI pede uma imagem durante o desenho (get). Se não está em memória, a
   requisição entra numa pilha (LIFO: o que está visível agora carrega antes).
2. Uma thread própria procura no disco; se não há, baixa (tentando as URLs
   candidatas em ordem), decodifica, reduz para no máximo MAX_DIM px com
   filtragem linear e grava um PNG pequeno no cache.
3. A superfície pronta volta para a thread da UI, que cria a textura (GPU).

Memória: LRU de texturas com limite de itens. Disco: limite em MB com remoção
dos arquivos menos usados. Imagens que não existem em nenhuma URL ficam
marcadas por 7 dias para não repetir downloads.
"""
import collections
import ctypes
import hashlib
import logging
import os
import threading
import time

import sdl2
import sdl2.sdlimage as img

from . import net

log = logging.getLogger("retrohub.images")

MAX_DIM = 320
MISS_TTL = 7 * 86400
PIXEL_ART_MAX = 256        # imagens pequenas são pixel art: escala sem suavizar
MAX_PENDING = 48


class Image(object):
    __slots__ = ("tex", "w", "h", "pixel")

    def __init__(self, tex, w, h, pixel):
        self.tex, self.w, self.h, self.pixel = tex, w, h, pixel


class ImageCache(object):
    def __init__(self, renderer, cache_dir, max_mb=300, mem_items=64, wake=None):
        self.r = renderer
        self.dir = os.path.join(cache_dir, "images")
        os.makedirs(self.dir, exist_ok=True)
        self.max_bytes = int(max_mb) * 1024 * 1024
        self.mem_items = mem_items
        self.wake = wake or (lambda: None)
        self._tex = collections.OrderedDict()
        self._state = {}                     # key -> "queued" | "missing"
        self._stack = []
        self._ready = collections.deque()
        self._cv = threading.Condition()
        self._stop = False
        self._prune_requested = True
        self._thread = threading.Thread(target=self._loop, name="retrohub-img")
        self._thread.daemon = True
        self._thread.start()

    # ------------------------------------------------------------ API da UI
    def get(self, urls):
        """Retorna Image se pronta; senão agenda o carregamento e retorna None."""
        if not urls:
            return None
        if isinstance(urls, str):
            urls = [urls]
        key = urls[0]
        im = self._tex.get(key)
        if im is not None:
            self._tex.move_to_end(key)
            return im
        if key not in self._state:
            self._state[key] = "queued"
            with self._cv:
                self._stack.append((key, tuple(urls)))
                if len(self._stack) > MAX_PENDING:
                    old_key, _ = self._stack.pop(0)
                    self._state.pop(old_key, None)
                self._cv.notify()
        return None

    def is_missing(self, urls):
        if not urls:
            return True
        key = urls if isinstance(urls, str) else urls[0]
        return self._state.get(key) == "missing"

    def poll(self):
        """Na thread da UI: cria texturas das imagens prontas. Retorna True se algo mudou."""
        changed = False
        while self._ready:
            key, surf, pixel = self._ready.popleft()
            if surf is None:
                self._state[key] = "missing"
                changed = True
                continue
            if hasattr(sdl2, "SDL_SetTextureScaleMode"):
                tex = sdl2.SDL_CreateTextureFromSurface(self.r, surf)
                try:
                    sdl2.SDL_SetTextureScaleMode(tex, sdl2.SDL_ScaleModeNearest if pixel else sdl2.SDL_ScaleModeLinear)
                except Exception:   # SDL < 2.0.12
                    pass
            else:
                tex = sdl2.SDL_CreateTextureFromSurface(self.r, surf)
            w, h = surf.contents.w, surf.contents.h
            sdl2.SDL_FreeSurface(surf)
            if not tex:
                self._state[key] = "missing"
                continue
            self._tex[key] = Image(tex, w, h, pixel)
            self._state.pop(key, None)
            while len(self._tex) > self.mem_items:
                old_key, old = self._tex.popitem(last=False)
                sdl2.SDL_DestroyTexture(old.tex)
            changed = True
        return changed

    def set_limit(self, max_mb):
        self.max_bytes = int(max_mb) * 1024 * 1024
        self._prune_requested = True
        with self._cv:
            self._cv.notify()

    def disk_usage(self):
        total = n = 0
        try:
            for name in os.listdir(self.dir):
                if name.endswith(".png"):
                    try:
                        total += os.path.getsize(os.path.join(self.dir, name))
                        n += 1
                    except OSError:
                        pass
        except OSError:
            pass
        return total, n

    def clear_disk(self):
        """Apaga somente os arquivos do próprio cache de imagens."""
        removed = 0
        for name in os.listdir(self.dir):
            if name.endswith((".png", ".miss", ".tmp")):
                try:
                    os.remove(os.path.join(self.dir, name))
                    removed += 1
                except OSError:
                    pass
        self._state.clear()
        return removed

    def clear_memory(self):
        for im in self._tex.values():
            sdl2.SDL_DestroyTexture(im.tex)
        self._tex.clear()

    def stop(self):
        with self._cv:
            self._stop = True
            self._cv.notify()
        self.clear_memory()

    # ------------------------------------------------------------ thread
    def _path(self, key):
        return os.path.join(self.dir, hashlib.sha1(key.encode("utf-8")).hexdigest())

    def _loop(self):
        while True:
            with self._cv:
                while not self._stack and not self._stop and not self._prune_requested:
                    self._cv.wait()
                if self._stop:
                    return
                job = self._stack.pop() if self._stack else None
            if self._prune_requested:
                self._prune_requested = False
                self._prune()
            if job is None:
                continue
            key, urls = job
            try:
                surf, pixel = self._load(key, urls)
            except Exception:
                log.exception("imagem %s", key)
                surf, pixel = None, False
            self._ready.append((key, surf, pixel))
            self.wake()

    def _load(self, key, urls):
        base = self._path(key)
        png, miss = base + ".png", base + ".miss"
        if os.path.exists(png):
            surf = img.IMG_Load(png.encode("utf-8"))
            if surf:
                try:
                    os.utime(png, None)
                except OSError:
                    pass
                w, h = surf.contents.w, surf.contents.h
                return surf, max(w, h) <= PIXEL_ART_MAX
        if os.path.exists(miss) and time.time() - os.path.getmtime(miss) < MISS_TTL:
            return None, False
        for url in urls:
            try:
                resp = net.get(url, timeout=20, max_bytes=8 * 1024 * 1024, headers={"Accept": "image/*"})
            except net.NetError as e:
                if e.kind in ("offline", "timeout"):
                    return None, False          # sem rede: não marca como ausente
                continue
            surf = self._decode(resp.body)
            if not surf:
                continue
            w, h = surf.contents.w, surf.contents.h
            pixel = max(w, h) <= PIXEL_ART_MAX
            surf = self._shrink(surf)
            tmp = png + ".tmp"
            if img.IMG_SavePNG(surf, tmp.encode("utf-8")) == 0:
                try:
                    os.replace(tmp, png)
                except OSError:
                    pass
            self._prune_requested = True
            return surf, pixel
        with open(miss, "w"):
            pass
        return None, False

    @staticmethod
    def _decode(data):
        buf = ctypes.create_string_buffer(data, len(data))
        rw = sdl2.SDL_RWFromConstMem(buf, len(data))
        surf = img.IMG_Load_RW(rw, 1)
        if not surf:
            return None
        conv = sdl2.SDL_ConvertSurfaceFormat(surf, sdl2.SDL_PIXELFORMAT_ARGB8888, 0)
        sdl2.SDL_FreeSurface(surf)
        return conv or None

    @staticmethod
    def _shrink(surf):
        """Reduz pela metade repetidamente (filtro linear = média 2x2) até caber em MAX_DIM."""
        while max(surf.contents.w, surf.contents.h) > MAX_DIM:
            w, h = surf.contents.w, surf.contents.h
            scale = max(0.5, MAX_DIM / float(max(w, h)))
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            dst = sdl2.SDL_CreateRGBSurfaceWithFormat(0, nw, nh, 32, sdl2.SDL_PIXELFORMAT_ARGB8888)
            ok = -1
            try:
                ok = sdl2.SDL_SoftStretchLinear(surf, None, dst, None)
            except Exception:
                ok = -1
            if ok != 0:
                sdl2.SDL_BlitScaled(surf, None, dst, None)
            sdl2.SDL_FreeSurface(surf)
            surf = dst
        return surf

    def _prune(self):
        try:
            files = []
            total = 0
            for name in os.listdir(self.dir):
                p = os.path.join(self.dir, name)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                total += st.st_size
                files.append((st.st_mtime, st.st_size, p))
            if total <= self.max_bytes:
                return
            files.sort()
            for _, size, p in files:
                if total <= self.max_bytes * 0.9:
                    break
                try:
                    os.remove(p)
                    total -= size
                except OSError:
                    pass
            log.info("cache de imagens reduzido para %.1f MB", total / 1048576.0)
        except OSError as e:
            log.warning("prune: %s", e)
