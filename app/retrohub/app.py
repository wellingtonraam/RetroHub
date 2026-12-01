"""Aplicação: inicialização do SDL, pilha de telas e loop principal.

O loop só redesenha quando algo muda (entrada, animação, relógio), e fica
bloqueado em SDL_WaitEventTimeout no resto do tempo, para quase não usar CPU.
"""
from .i18n import _
import ctypes
import logging
import logging.handlers
import os
import sys
import time
import traceback

from . import VERSION
from .config import Config
from .env import Env


def _setup_logging(env):
    path = os.path.join(env.data_dir, "retrohub.log")
    handler = logging.handlers.RotatingFileHandler(path, maxBytes=256 * 1024, backupCount=1, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)
    if not env.is_device:
        root.addHandler(logging.StreamHandler(sys.stderr))
    return path


class App(object):
    def __init__(self, env):
        import sdl2
        import sdl2.sdlttf as ttf
        from .input import InputManager
        from .ui import theme as T
        from .ui.gfx import Gfx

        self.sdl2 = sdl2
        self.T = T
        self.env = env
        self.log = logging.getLogger("retrohub")
        self.config = Config(env.data_dir)
        self.stack = []
        self.running = True
        self._dirty = True
        self._toast = None
        self.show_perf = bool(self.config.get("show_perf"))
        self._frames = 0
        self._fps = 0.0
        self._fps_t = time.monotonic()
        self._rss = None

        sdl2.SDL_SetHint(sdl2.SDL_HINT_RENDER_SCALE_QUALITY, b"1")
        sdl2.SDL_SetHint(sdl2.SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS, b"1")
        if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO | sdl2.SDL_INIT_JOYSTICK | sdl2.SDL_INIT_GAMECONTROLLER) != 0:
            raise RuntimeError("SDL_Init: " + sdl2.SDL_GetError().decode())
        if ttf.TTF_Init() != 0:
            raise RuntimeError("TTF_Init falhou")

        db = os.path.join(env.assets_dir, "gamecontrollerdb.txt")
        if os.path.isfile(db):
            sdl2.SDL_GameControllerAddMappingsFromFile(db.encode("utf-8"))

        driver = sdl2.SDL_GetCurrentVideoDriver()
        self.video_driver = driver.decode() if driver else "?"

        if env.is_device:
            mode = sdl2.SDL_DisplayMode()
            sdl2.SDL_GetDesktopDisplayMode(0, ctypes.byref(mode))
            w, h = (mode.w or T.W), (mode.h or T.H)
            flags = sdl2.SDL_WINDOW_FULLSCREEN | sdl2.SDL_WINDOW_SHOWN
            self.window = sdl2.SDL_CreateWindow(b"RetroHub", 0, 0, w, h, flags)
            sdl2.SDL_ShowCursor(sdl2.SDL_DISABLE)
        else:
            scale = float(os.environ.get("RETROHUB_SCALE", "1"))
            w, h = int(T.W * scale), int(T.H * scale)
            self.window = sdl2.SDL_CreateWindow(
                (_("RetroHub %s (simulador)") % VERSION).encode("utf-8"),
                sdl2.SDL_WINDOWPOS_CENTERED, sdl2.SDL_WINDOWPOS_CENTERED, w, h,
                sdl2.SDL_WINDOW_SHOWN | sdl2.SDL_WINDOW_RESIZABLE)
        if not self.window:
            raise RuntimeError("SDL_CreateWindow: " + sdl2.SDL_GetError().decode())

        self.renderer = sdl2.SDL_CreateRenderer(
            self.window, -1, sdl2.SDL_RENDERER_ACCELERATED | sdl2.SDL_RENDERER_PRESENTVSYNC)
        if not self.renderer:
            self.log.warning("renderer acelerado indisponível, usando software")
            self.renderer = sdl2.SDL_CreateRenderer(self.window, -1, sdl2.SDL_RENDERER_SOFTWARE)
        info = sdl2.SDL_RendererInfo()
        sdl2.SDL_GetRendererInfo(self.renderer, ctypes.byref(info))
        self.renderer_name = info.name.decode() if info.name else "?"
        ow, oh = ctypes.c_int(), ctypes.c_int()
        sdl2.SDL_GetRendererOutputSize(self.renderer, ctypes.byref(ow), ctypes.byref(oh))
        self.output_w, self.output_h = ow.value, oh.value
        sdl2.SDL_RenderSetLogicalSize(self.renderer, T.W, T.H)

        T.apply(self.config.get("theme", T.DEFAULT))
        from . import i18n
        i18n.set_language(self.config.get("language") or i18n.detect())
        self.gfx = Gfx(self.renderer, T.W, T.H, env.fonts_dir)
        self._splash(_("Carregando…"))
        self.input = InputManager(self.config)
        from .platforms import PlatformRegistry
        from .tasks import TaskRunner
        self.tasks = TaskRunner(self.wake)
        self.sync_tasks = TaskRunner(self.wake, name="retrohub-sync")
        self.platforms = PlatformRegistry(env, self.config)
        self.count_games()

        from .sources import SourceManager
        from .store import Store
        self.store = Store(env.data_dir)
        self.sources = SourceManager(self.store, wake=self.wake)
        from . import resolvers, smb
        self.smb = smb.Registry(self.config)
        self.sources.smb_registry = self.smb
        resolvers.SMB_REGISTRY = self.smb
        self.data_version = 0
        self._syncing = set()
        self.sources.ensure_defaults()

        from .catalog import Catalog
        from .images import ImageCache
        self.catalog = Catalog(self.store)
        self.images = ImageCache(self.renderer, env.cache_dir, max_mb=self.config.get("image_cache_mb", 300),
                                 wake=self.wake)
        from .downloads import DownloadManager
        self.installed_session = 0
        self._choices = []
        self._installed_platforms = []
        self.downloads = DownloadManager(self.store, env, self.platforms, wake=self.wake,
                                         max_parallel=self.config.get("max_downloads", 1),
                                         auto_install=lambda: bool(self.config.get("auto_install", True)),
                                         on_installed=self._installed_platforms.append,
                                         extract_policy=self.extract_policy,
                                         on_needs_choice=lambda did, title: self._choices.append(title))
        self._auto_sync()
        self.log.info("RetroHub %s | modo=%s | vídeo=%s | renderer=%s | saída=%dx%d | python=%s",
                      VERSION, env.mode_label, self.video_driver, self.renderer_name,
                      self.output_w, self.output_h, sys.version.split()[0])

    def _splash(self, message):
        """Primeiro quadro imediato (antes de abrir banco, fontes e pastas)."""
        g, T = self.gfx, self.T
        g.backdrop()
        g.text("RETROHUB", T.W // 2, T.H // 2 - 40, T.FONT_PIXEL, 40, T.TEXT, align="center", valign="middle")
        g.rect(T.W // 2 - 90, T.H // 2 + 2, 110, 4, T.ACCENT)
        g.rect(T.W // 2 + 20, T.H // 2 + 2, 70, 4, T.ACCENT2)
        g.text(message, T.W // 2, T.H // 2 + 46, T.FONT_SEMI, 20, T.MUTED, align="center", valign="middle")
        self.sdl2.SDL_RenderPresent(self.renderer)

    def set_language(self, code):
        """Troca o idioma e recria as telas (os textos das telas são montados ao criá-las)."""
        from . import i18n
        from .ui.screens.main import MainScreen
        first = not self.config.get("language")
        i18n.set_language(code)
        self.config.set("language", code)
        while self.stack:
            self.stack.pop().on_exit()
        main = MainScreen(self)
        self.push(main)
        if not first:
            main.select_tab(len(main.tabs) - 1)       # volta para Ajustes
        self.data_changed()

    def set_theme(self, name):
        self.T.apply(name)
        self.config.set("theme", self.T.CURRENT)
        self._dirty = True

    # ------------------------------------------------------------ serviços
    def wake(self):
        """Acorda o loop principal (seguro para chamar de outros threads)."""
        ev = self.sdl2.SDL_Event()
        ev.type = self.sdl2.SDL_USEREVENT
        self.sdl2.SDL_PushEvent(ctypes.byref(ev))

    def count_games(self, only=None):
        """Conta os jogos de cada plataforma em segundo plano (somente leitura)."""
        from .platforms import count_games
        for pf in self.platforms.ordered():
            if only and pf.platform.id != only:
                continue
            if not pf.exists:
                pf.game_count = 0 if pf.path else None
                continue
            pf.game_count = None

            def done(result, pf=pf, path=pf.path):
                if pf.path == path:
                    pf.game_count = result if isinstance(result, int) else None
            self.tasks.submit(count_games, pf.path, pf.extensions, on_done=done, on_error=done)

    def poll_background(self):
        """Processa, na thread da UI, tudo o que as threads de trabalho produziram."""
        changed = self.drain_tasks()
        if self.sources.batches != getattr(self, "_seen_batches", 0):
            now = time.time()
            if now - getattr(self, "_batch_refresh", 0) >= 3.0:
                self._seen_batches = self.sources.batches
                self._batch_refresh = now
                self.data_changed()
                changed = True
        if self.images.poll():
            changed = True
        while self._choices:
            self.toast(_("\u201c%s\u201d baixado: escolha extrair ou manter em Downloads") % self._choices.pop(0),
                       seconds=4)
            changed = True
        while self._installed_platforms:
            pid = self._installed_platforms.pop(0)
            self.installed_session += 1
            self.count_games(only=pid)
            self.data_changed()
            changed = True
        return changed

    def drain_tasks(self):
        """Executa, na thread da UI, os callbacks das tarefas concluídas."""
        a = self.tasks.drain()
        b = self.sync_tasks.drain()
        return a or b

    def data_changed(self):
        """Fontes/itens mudaram: telas que dependem disso refazem suas consultas."""
        self.data_version += 1
        self._dirty = True

    def sync_sources(self, ids=None):
        """Sincroniza fontes em segundo plano (uma por vez, na thread de sincronização)."""
        if ids is None:
            ids = [s["id"] for s in self.store.sources() if s["enabled"]]
        for sid in ids:
            if sid in self._syncing:
                continue
            self._syncing.add(sid)
            self.store.update_source(sid, status="pending")

            def done(_result, sid=sid):
                self._syncing.discard(sid)
                self.data_changed()
                if not self._syncing:
                    self.refresh_catalog()
            self.sync_tasks.submit(self.sources.sync, sid, on_done=done, on_error=done)

    def refresh_catalog(self):
        """Baixa metadados libretro das plataformas que precisam (em segundo plano)."""
        def job():
            fetched = 0
            for p in self.catalog.needed_thumb_platforms():   # capas pelo nome primeiro: é o mais visível
                try:
                    self.catalog.fetch_thumbs(p)
                    fetched += 1
                except Exception as e:  # noqa: BLE001
                    self.log.warning("índice de imagens %s: %s", p, e)
            for p in self.catalog.needed_platforms():
                try:
                    self.catalog.fetch(p)
                    fetched += 1
                except Exception as e:  # noqa: BLE001
                    self.log.warning("catálogo %s: %s", p, e)
            return fetched

        def done(n):
            if isinstance(n, int) and n:
                self.data_changed()
        self.sync_tasks.submit(job, on_done=done, on_error=done)

    def _auto_sync(self):
        """Ao abrir: sincroniza fontes nunca sincronizadas ou com mais de 24 h."""
        now = time.time()
        stale = [s["id"] for s in self.store.sources()
                 if s["enabled"] and (not s["synced_at"] or now - s["synced_at"] > 86400 or s["status"] == "syncing")]
        if stale:
            self.sync_sources(stale)
        else:
            self.refresh_catalog()

    def reload_platforms(self):
        self.platforms.reload()
        self.count_games()
        self._dirty = True

    # ------------------------------------------------------------ stack
    @property
    def top(self):
        return self.stack[-1] if self.stack else None

    def push(self, screen):
        if self.top:
            self.input.release_all()
        self.stack.append(screen)
        self.input.text_mode = bool(screen.text_input)
        self._sync_text_input()
        screen.on_enter()
        self._fade = time.monotonic()
        self._dirty = True

    def pop(self):
        if not self.stack:
            return
        screen = self.stack.pop()
        screen.on_exit()
        self.input.release_all()
        self.input.text_mode = bool(self.top and self.top.text_input)
        self._sync_text_input()
        self._dirty = True
        if not self.stack:
            self.running = False

    def _sync_text_input(self):
        if self.input.text_mode:
            self.sdl2.SDL_StartTextInput()
        else:
            self.sdl2.SDL_StopTextInput()

    def request_redraw(self):
        self._dirty = True

    def toast(self, message, seconds=2.5):
        self._toast = (message, time.monotonic() + seconds)
        self._dirty = True

    def confirm_quit(self):
        from .ui.screens.dialog import ConfirmDialog
        if isinstance(self.top, ConfirmDialog):
            return
        self.push(ConfirmDialog(self, _("Sair do RetroHub?"), _("Você voltará para o EmulationStation."),
                                self.quit, yes=_("Sair"), no=_("Ficar")))

    def quit(self):
        if self.installed_session and not getattr(self, "_asked_restart", False):
            from .ui.screens.dialog import ConfirmDialog
            self._asked_restart = True
            self.push(ConfirmDialog(
                self, _("Atualizar a biblioteca?"),
                _("Você instalou jogos nesta sessão. O EmulationStation precisa reiniciar para mostrá-los."),
                self._quit_restart_es, yes=_("Reiniciar ES"), no=_("Só sair"), on_no=self._quit_now))
            return
        self._quit_now()

    def extract_policy(self, pid):
        from .ui.screens.extract_policy import get_policy
        return get_policy(self, pid)

    def _quit_now(self):
        self.running = False

    def _quit_restart_es(self):
        """Pede ao lançador (RetroHub.sh) para reiniciar o EmulationStation depois que o app fechar."""
        try:
            with open(os.path.join(self.env.data_dir, "restart-es"), "w") as f:
                f.write("1")
        except OSError as e:
            self.log.warning("não gravou o pedido de reinício: %s", e)
        self.running = False

    # ------------------------------------------------------------ loop
    def _dispatch(self, kind, value):
        top = self.top
        if top is None:
            return
        if kind == "press":
            if value == "select":
                self._select_combo = False
            elif self.input.is_held("select"):
                self._select_combo = True
            if value == "start" and self.input.is_held("select"):
                self.confirm_quit()
            elif value == "r1" and self.input.is_held("select"):
                self._toggle_perf()
            elif top.on_action(value):
                self._dirty = True
        elif kind == "release":
            if top.on_release(value):
                self._dirty = True
            # SELECT sozinho (sem combinação) gera "select_tap", usado para abrir imagens
            if value == "select" and not getattr(self, "_select_combo", True) and self.top is top:
                self._select_combo = True
                if top.on_action("select_tap"):
                    self._dirty = True
        elif kind == "text":
            if top.on_text(value):
                self._dirty = True
        elif kind == "devices":
            if top.on_devices_changed():
                self._dirty = True
            self._check_mapping()
        elif kind == "perf":
            self._toggle_perf()

    def _toggle_perf(self):
        self.show_perf = not self.show_perf
        self.config.set("show_perf", self.show_perf)
        self._dirty = True

    def _check_mapping(self):
        from .ui.screens.controller import ControllerWizard
        if not self.env.is_device or isinstance(self.top, ControllerWizard):
            return
        pending = self.input.devices_needing_mapping()
        if pending:
            self.push(ControllerWizard(self, pending[0], first_run=True))

    def _draw(self):
        g, T = self.gfx, self.T
        # desenha a partir da última tela opaca
        start = 0
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i].opaque:
                start = i
                break
        for screen in self.stack[start:]:
            screen.draw(g)
        # transição: a tela nova aparece com um esmaecimento rápido (120 ms)
        fade = getattr(self, "_fade", 0)
        if fade:
            k = (time.monotonic() - fade) / 0.12
            if k < 1:
                g.rect(0, 0, T.W, T.H, T.a(T.BG_BOTTOM, int(170 * (1 - k))))
                self._dirty = True
            else:
                self._fade = 0
        from .ui import widgets as W
        W.hints_bar(g, self.top.hints() if self.top else [])
        if self._toast:
            msg, until = self._toast
            if time.monotonic() < until:
                tw, __ = g.measure(msg, T.FONT_SEMI, 22)
                x = (T.W - tw) // 2 - 28
                y = T.H - T.FOOTER_H - 80
                g.rrect(x, y, tw + 56, 56, 28, T.a(T.SUNKEN, 240))
                g.rrect_outline(x, y, tw + 56, 56, 28, 2, T.ACCENT2)
                g.text(msg, T.W // 2, y + 28, T.FONT_SEMI, 22, T.TEXT, align="center", valign="middle")
            else:
                self._toast = None
        if self.show_perf:
            self._frames += 1
            now = time.monotonic()
            if now - self._fps_t >= 1.0:
                self._fps = self._frames / (now - self._fps_t)
                self._frames = 0
                self._fps_t = now
                from .sysinfo import process_rss_mb
                self._rss = process_rss_mb()
            label = "%4.1f fps  %s" % (self._fps, ("%.1f MB" % self._rss) if self._rss else "")
            g.rect(0, 0, 200, 26, (0, 0, 0, 180))
            g.text(label, 8, 3, T.FONT_SEMI, 16, T.OK)
        self.sdl2.SDL_RenderPresent(self.renderer)

    def update_screens(self, dt):
        """Atualiza todas as telas (as de baixo continuam visíveis atrás de modais)."""
        changed = False
        for screen in list(self.stack):
            if screen.update(dt):
                changed = True
        return changed

    def run(self, first_screen):
        sdl2 = self.sdl2
        self.push(first_screen)
        # Controles já conectados chegam como SDL_JOYDEVICEADDED na primeira leitura.
        ev = sdl2.SDL_Event()
        last = time.monotonic()
        while self.running:
            # quanto tempo podemos dormir esperando eventos
            animating = self._dirty or self.show_perf
            wait_ms = 0 if animating else 250
            rep = self.input.next_repeat_in()
            if rep is not None:
                wait_ms = min(wait_ms, int(rep * 1000))
            if self._toast:
                wait_ms = min(wait_ms, 100)
            got = sdl2.SDL_WaitEventTimeout(ctypes.byref(ev), max(1, wait_ms)) if wait_ms else sdl2.SDL_PollEvent(ctypes.byref(ev))
            while got:
                if ev.type == sdl2.SDL_QUIT:
                    self.running = False
                elif ev.type == sdl2.SDL_WINDOWEVENT:
                    self._dirty = True
                elif ev.type == sdl2.SDL_USEREVENT:
                    self._dirty = True  # um trabalhador avisou que há novidade (resultado, progresso)
                else:
                    for kind, value in self.input.handle(ev):
                        self._dispatch(kind, value)
                got = sdl2.SDL_PollEvent(ctypes.byref(ev))
            for kind, value in self.input.update():
                self._dispatch(kind, value)
            if self.poll_background():
                self._dirty = True
            if not self.running or not self.stack:
                break
            now = time.monotonic()
            dt = min(0.1, now - last)
            last = now
            if self.update_screens(dt):
                self._dirty = True
            if self._toast and time.monotonic() >= self._toast[1]:
                self._dirty = True
            if self._dirty:
                self._dirty = False
                self._draw()

    def shutdown(self):
        sdl2 = self.sdl2
        import sdl2.sdlttf as ttf
        while self.stack:
            self.stack.pop().on_exit()
        self.tasks.stop()
        self.images.stop()
        self.downloads.shutdown()
        for sid in list(self._syncing):
            self.sources.cancel(sid)
        self.sync_tasks.stop()
        for dev in list(self.input.devices.values()):
            dev.close()
        self.gfx.destroy()
        sdl2.SDL_DestroyRenderer(self.renderer)
        sdl2.SDL_DestroyWindow(self.window)
        ttf.TTF_Quit()
        sdl2.SDL_Quit()


def main(app_dir):
    env = Env(app_dir)
    log_path = _setup_logging(env)
    log = logging.getLogger("retrohub")
    app = None
    try:
        app = App(env)
        from .ui.screens.main import MainScreen
        if not app.config.get("language"):
            from .ui.screens.language_screen import LanguageScreen
            app.stack.append(MainScreen(app))     # fica embaixo da escolha de idioma
            app.run(LanguageScreen(app, first_run=True))
        else:
            app.run(MainScreen(app))
        return 0
    except Exception:
        log.error("erro fatal:\n%s", traceback.format_exc())
        sys.stderr.write(_("RetroHub falhou. Veja o log em %s\n") % log_path)
        return 1
    finally:
        if app is not None:
            try:
                app.shutdown()
            except Exception:
                log.error("erro ao encerrar:\n%s", traceback.format_exc())
        log.info("RetroHub encerrado")
