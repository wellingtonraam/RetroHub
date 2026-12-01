"""Teste automÃ¡tico do simulador: roda o app sem janela visÃ­vel, executa uma
sequÃªncia de aÃ§Ãµes e salva capturas PNG de cada estado em .dev/snapshots.

Usa a rede de verdade (sincroniza o Homebrew Hub). A primeira execuÃ§Ã£o demora
~2 min; as seguintes fazem sincronizaÃ§Ã£o incremental.

Uso: .dev\\venv\\Scripts\\python.exe tools\\snapshot.py
(rode antes tools\\make_sim_env.py para criar o ambiente de teste)
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(ROOT, "app")
OUT = os.path.join(ROOT, ".dev", "snapshots")
os.environ["RETROHUB_SIM"] = "1"
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.join(APP_DIR, "vendor"))
sys.path.insert(0, APP_DIR)

import sdl2  # noqa: E402
import sdl2.sdlimage as img  # noqa: E402
from retrohub.app import App, _setup_logging  # noqa: E402
from retrohub.env import Env  # noqa: E402
from retrohub.ui.screens.main import MainScreen  # noqa: E402


def snap(app, name):
    app._draw()
    surf = sdl2.SDL_CreateRGBSurfaceWithFormat(0, app.output_w, app.output_h, 32, sdl2.SDL_PIXELFORMAT_ARGB8888)
    sdl2.SDL_RenderReadPixels(app.renderer, None, sdl2.SDL_PIXELFORMAT_ARGB8888,
                              surf.contents.pixels, surf.contents.pitch)
    img.IMG_SavePNG(surf, os.path.join(OUT, name + ".png").encode("utf-8"))
    sdl2.SDL_FreeSurface(surf)
    print("snap", name, "| topo:", type(app.top).__name__)


def pump(app, seconds=0.0):
    end = time.time() + seconds
    while True:
        app.poll_background()
        app.update_screens(0.05)
        if time.time() >= end:
            break
        time.sleep(0.05)


def act(app, *actions):
    for a in actions:
        app._dispatch("press", a)
        app._dispatch("release", a)
        pump(app)
    pump(app, 0.3)


def type_text(app, text):
    for ch in text:
        app._dispatch("text", ch)


def wait_images(app, seconds=4):
    end = time.time() + seconds
    while time.time() < end:
        app._draw()
        app.images.poll()
        pump(app, 0.25)
        if not app.images._stack and not app.images._ready and time.time() > end - seconds + 1.0:
            break
    app.images.poll()


def open_setting(app, main_screen, label):
    """Abre um item de Ajustes pelo nome (não depende da posição na lista)."""
    main_screen.select_tab(5)
    menu = main_screen.panel.menu
    menu.sel = [i for i, it in enumerate(menu.items) if it["label"].startswith(label)][0]
    act(app, "a")


def tap(app):
    """SELECT sozinho (press + release)."""
    app._dispatch("press", "select")
    app.input._held.add((("k", 0), "select"))
    app.input._held.discard((("k", 0), "select"))
    app._dispatch("release", "select")
    pump(app, 0.2)


def wait_sync(app, timeout=400):
    t = time.time()
    while app._syncing and time.time() - t < timeout:
        pump(app, 0.5)
    pump(app, 0.3)
    print("sincronizaÃ§Ã£o terminou em %.0fs" % (time.time() - t))


def main():
    import faulthandler
    faulthandler.dump_traceback_later(int(os.environ.get("SNAPSHOT_TIMEOUT", "420")), exit=True)
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):
        if os.path.isfile(os.path.join(OUT, f)):
            os.remove(os.path.join(OUT, f))
    env = Env(APP_DIR)
    _setup_logging(env)
    app = App(env)
    for s in app.store.sources():          # limpa fontes de testes anteriores
        if not s["builtin"]:
            app.sources.remove(s["id"])
    for r in app.downloads.rows():          # limpa instalações de execuções anteriores
        if r["status"] == "installed":
            app.downloads.uninstall(r["id"])
        app.downloads.remove(r["id"])
    app.installed_session = 0
    app.config.set("auto_install", True)
    app.push(MainScreen(app))
    main_screen = app.top
    pump(app, 0.5)
    if app._syncing:
        main_screen.select_tab(4)
        pump(app, 3)
        snap(app, "00-fontes-sincronizando")
        main_screen.select_tab(0)
    wait_sync(app)
    pump(app, 1.0)
    wait_images(app)
    snap(app, "01-inicio")
    act(app, "down")
    wait_images(app)
    snap(app, "02-inicio-recentes")
    act(app, "a")
    wait_images(app, 6)
    snap(app, "03-pagina-do-jogo")
    act(app, "right")
    wait_images(app)
    snap(app, "04-pagina-proxima-imagem")
    act(app, "y")
    snap(app, "05-descricao")
    act(app, "b", "b", "up")

    act(app, "r1")
    wait_images(app, 6)
    snap(app, "06-explorar")
    act(app, "down", "right")
    wait_images(app)
    snap(app, "07-explorar-rolado")
    ex = main_screen.panel
    ex.focus = "platforms"
    act(app, "right", "right", "right", "right", "right")   # GBA
    act(app, "down")
    wait_images(app, 6)
    snap(app, "08-explorar-gba")
    if ex.genres:
        act(app, "right")
        wait_images(app)
        snap(app, "09-explorar-genero")
    print("explorar:", len(ex.all), "jogos GBA; gêneros:", ex.genres[:6])

    act(app, "r1")
    sp = main_screen.panel
    act(app, "a")
    type_text(app, "dice")
    act(app, "start")
    wait_images(app)
    snap(app, "10-pesquisa-com-capas")

    # fonte local com nome No-Intro: testa catálogo libretro (metadados + boxart)
    act(app, "r1", "r1", "x", "down", "down", "a")
    br = app.top
    br.sel = br.entries.index("tools")
    act(app, "a")
    br.sel = br.entries.index("fonte-exemplo.json")
    act(app, "a")
    wait_sync(app)
    pump(app, 1)
    while app.sync_tasks._jobs.qsize():
        pump(app, 0.5)
    pump(app, 2)
    src = [s for s in app.store.sources() if not s["builtin"]][0]
    print("fonte local:", src["name"], src["status"], src["item_count"])
    print("catálogo:", [dict(r) for r in app.store.conn().execute("SELECT * FROM catalog_meta")])

    act(app, "l1", "l1")
    sp.focus = "field"
    act(app, "a")
    for _ in range(10):
        app._dispatch("press", "b")
    type_text(app, "tetris")
    act(app, "start")
    wait_images(app, 8)
    snap(app, "11-pesquisa-catalogo")
    if sp.results:
        r0 = sp.results[0]
        print("catálogo libretro:", r0.title, r0.extra.get("year"), r0.extra.get("genre"), r0.extra.get("developer"))
        act(app, "a")
        wait_images(app, 8)
        snap(app, "12-jogo-catalogo")
        act(app, "b")

    # ---------------- etapa 5: visualizador e downloads
    main_screen.select_tab(1)
    ex = main_screen.panel
    ex.focus, ex.filter_idx, ex.genre = "grid", 0, None
    ex.run()
    pump(app, 1)
    tap(app)
    wait_images(app, 5)
    snap(app, "14-visualizador")
    act(app, "right")
    wait_images(app, 5)
    snap(app, "15-visualizador-proxima")
    tap(app)                                   # SELECT de novo fecha
    assert type(app.top).__name__ == "MainScreen"

    main_screen.select_tab(2)
    sp = main_screen.panel
    sp.focus = "field"
    act(app, "a")
    for _ in range(12):
        app._dispatch("press", "b")
    type_text(app, "annalog")
    act(app, "start")
    while sp.busy:
        pump(app, 0.1)
    assert sp.results and sp.results[0].title == "Annalog", [r.title for r in sp.results[:3]]
    act(app, "a")                              # abre o jogo
    act(app, "a")                              # baixar a opção do Homebrew Hub
    snap(app, "16-baixar-adicionado")
    t = time.time()
    while app.downloads.active_count() and time.time() - t < 60:
        pump(app, 0.3)
    pump(app, 0.5)
    snap(app, "17-jogo-baixado")
    act(app, "b")

    # download lento de um servidor local para ver progresso, pausa e retomada
    import http.server, threading as th
    BLOB = os.urandom(8 * 1024 * 1024)
    import io as _io, zipfile as _zf
    _b = _io.BytesIO()
    with _zf.ZipFile(_b, "w") as _z:
        _z.writestr("Jogo de Teste Compactado (World).gba", os.urandom(300000))
        _z.writestr("LEIA-ME.txt", b"arquivo de teste")
    zblob = _b.getvalue()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            blob = zblob if self.path.endswith(".zip") else BLOB
            start = int(self.headers["Range"].split("=")[1].split("-")[0]) if self.headers.get("Range") else 0
            self.send_response(206 if start else 200)
            if start:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(blob) - 1, len(blob)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(blob) - start))
            self.end_headers()
            try:
                for i in range(start, len(blob), 32768):
                    self.wfile.write(blob[i:i + 32768])
                    time.sleep(0.01)
            except OSError:
                pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    th.Thread(target=srv.serve_forever, daemon=True).start()
    from retrohub.search import GameResult, Option
    row = {"id": 0, "source_id": 99, "ext_id": "teste-local", "source_name": "Servidor de teste local",
           "title": "Arquivo de teste (8 MB)", "platform": "gba", "uris": '["http://127.0.0.1:%d/teste.gba"]'
           % srv.server_address[1], "extra": "{}"}
    res = GameResult([Option(row)])
    did = app.downloads.enqueue(res.options[0], res)
    main_screen.select_tab(3)
    t = time.time()
    while (app.downloads.live.get(did) is None or app.downloads.live[did].received < 2 * 1024 * 1024)             and time.time() - t < 30:
        pump(app, 0.2)
    snap(app, "18-downloads-progresso")
    app.downloads.pause(did)
    pump(app, 1.5)
    main_screen.panel.refresh()
    snap(app, "19-downloads-pausado")
    main_screen.panel.sel = [r["id"] for r in main_screen.panel.rows].index(did)
    act(app, "a")
    snap(app, "20-download-menu")
    act(app, "b")
    app.downloads.resume(did)
    t = time.time()
    while app.downloads.get(did)["status"] not in ("installed", "install_failed", "conflict") \
            and time.time() - t < 60:
        pump(app, 0.3)
    main_screen.panel.refresh()
    snap(app, "21-downloads-instalados")
    print("download local:", app.downloads.get(did)["status"], app.downloads.get(did)["installed_paths"])

    # ---------------- etapa 6: pergunta de extração ao baixar um .zip
    from retrohub.ui.screens.extract_policy import set_policy
    set_policy(app, "gba", "ask")
    zrow = dict(row, ext_id="teste-zip", title="Jogo de Teste Compactado",
                uris='["http://127.0.0.1:%d/jogo-teste.zip"]' % srv.server_address[1])
    zres = GameResult([Option(zrow)])
    from retrohub.ui.screens.game_screen import GameScreen
    app.push(GameScreen(app, zres))
    act(app, "a")
    snap(app, "22-perguntar-extrair")
    act(app, "a")                               # "Extrair"
    zid = app.downloads.for_item("99:teste-zip")["id"]
    t = time.time()
    while app.downloads.get(zid)["status"] not in ("installed", "install_failed", "conflict", "failed") \
            and time.time() - t < 60:
        pump(app, 0.3)
    pump(app, 0.5)
    snap(app, "23-jogo-instalado")
    zr = app.downloads.get(zid)
    print("zip:", zr["status"], zr["installed_paths"], zr["install_note"])
    assert zr["status"] == "installed"
    act(app, "b")
    main_screen.select_tab(3)
    main_screen.panel.refresh()
    pump(app, 0.5)
    snap(app, "24-downloads-instalado")
    main_screen.panel.sel = 0
    act(app, "a")
    snap(app, "25-menu-instalado")
    act(app, "b")

    open_setting(app, main_screen, "Arquivos compactados")
    snap(app, "26-ajustes-compactados")
    act(app, "down", "down", "down", "down", "a")     # GBA: perguntar -> sempre extrair
    snap(app, "27-ajustes-gba-extrair")
    act(app, "b")
    set_policy(app, "gba", "ask")

    # limpeza: desinstala o que o teste instalou (só os arquivos do RetroHub)
    for r in app.downloads.rows():
        if r["status"] == "installed":
            app.downloads.uninstall(r["id"])
        if r["final_path"] and os.path.exists(r["final_path"]):
            os.remove(r["final_path"])
        app.downloads.remove(r["id"])
    srv.shutdown()



    open_setting(app, main_screen, "Cache de imagens")
    snap(app, "13-cache-imagens")
    act(app, "b")
    used, n = app.images.disk_usage()
    print("cache: %.1f MB, %d imagens; texturas em memória: %d" % (used / 1048576.0, n, len(app.images._tex)))

    # sair: pergunta para reiniciar o EmulationStation
    while len(app.stack) > 1:
        app.pop()
    main_screen.select_tab(0)
    app.confirm_quit()
    act(app, "right", "a")                       # "Sair"
    snap(app, "28-reiniciar-es")
    act(app, "left", "a")                        # "Só sair"
    print("app encerrando:", not app.running)
    app.running = True

    app.sources.remove(src["id"])
    t = time.monotonic()
    for _ in range(60):
        app._draw()
    print("desenho mÃ©dio: %.2f ms/quadro (renderer %s)" % ((time.monotonic() - t) * 1000 / 60, app.renderer_name))
    app.shutdown()


if __name__ == "__main__":
    main()
