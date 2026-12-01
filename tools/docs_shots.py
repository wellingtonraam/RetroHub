"""Gera as capturas do tutorial (docs/img) a partir do simulador.

Usa só conteúdo livre: Homebrew Hub e o servidor Samba de teste (homebrews).
Rode antes tools\\make_sim_env.py e tools\\test_smb.py (cria o NAS de teste).

Uso: .dev\\venv\\Scripts\\python.exe tools\\docs_shots.py [pt|en]
     pt (padrão) grava em docs/img · en grava em docs/img/en
"""
import http.server
import io
import os
import sys
import threading
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app"), os.path.join(ROOT, "tools")]
os.environ["RETROHUB_SIM"] = "1"
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import snapshot as S  # noqa: E402
from retrohub import net, smb  # noqa: E402
from retrohub.app import App, _setup_logging  # noqa: E402
from retrohub.env import Env  # noqa: E402
from retrohub.search import GameResult, Option  # noqa: E402
from retrohub.i18n import tr  # noqa: E402
from retrohub.ui import theme as T  # noqa: E402
from retrohub.ui.screens.main import MainScreen  # noqa: E402

LANG = sys.argv[1] if len(sys.argv) > 1 else "pt"
S.OUT = os.path.join(ROOT, "docs", "img") if LANG == "pt" else os.path.join(ROOT, "docs", "img", LANG)
ANNALOG = "https://hh3.gbdev.io/static/database-nes/entries/annalog/annalog.nes"


def shot(app, name):
    S.wait_images(app, 4)
    S.snap(app, name)


def open_setting(app, ms, label):
    ms.select_tab(5)
    menu = ms.panel.menu
    menu.sel = [i for i, it in enumerate(menu.items) if it["label"].startswith(tr(label))][0]
    S.act(app, "a")


def search(app, ms, text):
    ms.select_tab(2)
    sp = ms.panel
    sp.focus = "field"
    S.act(app, "a")
    for _ in range(20):
        app._dispatch("press", "b")
    S.type_text(app, text)
    S.act(app, "start")
    while sp.busy:
        S.pump(app, 0.1)
    return sp


def slow_server(payloads):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            blob = payloads[self.path.rsplit("/", 1)[-1]]
            start = int(self.headers["Range"].split("=")[1].split("-")[0]) if self.headers.get("Range") else 0
            self.send_response(206 if start else 200)
            if start:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(blob) - 1, len(blob)))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(len(blob) - start))
            self.end_headers()
            try:
                for i in range(start, len(blob), 4096):
                    self.wfile.write(blob[i:i + 4096])
                    time.sleep(0.02)
            except OSError:
                pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    os.makedirs(S.OUT, exist_ok=True)
    for f in os.listdir(S.OUT):
        if f.endswith(".png"):
            os.remove(os.path.join(S.OUT, f))
    env = Env(os.path.join(ROOT, "app"))
    _setup_logging(env)
    app = App(env)
    from retrohub import i18n
    i18n.set_language(LANG)
    app.set_theme("matrix")
    app.config.set("auto_install", True)
    # só conteúdo livre: remove fontes de teste com nomes comerciais
    for s in app.store.sources():
        if s["kind"] == "json":
            app.sources.remove(s["id"])
    for r in app.downloads.rows():
        if r["status"] == "installed":
            app.downloads.uninstall(r["id"])
        app.downloads.remove(r["id"])
    nas = os.path.relpath(os.path.join(ROOT, ".dev", "sim", "nas"), "D:\\").replace("\\", "/")
    server = smb.Server(name=("Meu servidor" if LANG == "pt" else "My server"), host="localhost", share="D$/" + nas)
    app.smb.save(server)
    src = app.store.source_by_url(server.url())
    sid = src["id"] if src else app.sources.add(server.url())
    app.store.update_source(sid, name="Samba: " + server.name)
    app.sync_sources([sid])
    app.data_changed()

    app.push(MainScreen(app))
    ms = app.top
    S.pump(app, 1)
    S.wait_sync(app)
    S.pump(app, 1)

    # ---- Início, Explorar, jogo, imagens
    ms.select_tab(0)
    shot(app, "01-inicio")
    ms.select_tab(1)
    S.pump(app, 1)
    shot(app, "02-explorar")
    ex = ms.panel
    ex.focus = "platforms"
    S.act(app, "right", "right", "right", "right", "right")      # GBA
    S.act(app, "down")
    shot(app, "03-explorar-filtros")
    ex.focus, ex.filter_idx, ex.genre = "grid", 0, None
    ex.run()
    S.pump(app, 1)
    ex.sel = 0
    S.act(app, "a")
    shot(app, "04-pagina-do-jogo")
    S.tap(app)
    shot(app, "05-imagem-tela-cheia")
    S.act(app, "b", "y")
    shot(app, "06-descricao")
    S.act(app, "b", "b")

    # ---- Pesquisa e teclado
    ms.select_tab(2)
    ms.panel.focus = "field"
    S.act(app, "a")
    S.type_text(app, "dice")
    S.act(app, "down", "right")
    shot(app, "07-teclado-virtual")
    S.act(app, "start")
    while ms.panel.busy:
        S.pump(app, 0.1)
    shot(app, "08-pesquisa")

    # ---- Fontes
    ms.select_tab(4)
    S.pump(app, 0.5)
    ms.panel.refresh()
    shot(app, "09-fontes")
    S.act(app, "x")
    shot(app, "10-adicionar-fonte")
    S.act(app, "a")                                        # Samba
    shot(app, "11-servidores-samba")
    S.act(app, "down", "a")                                # Novo servidor
    shot(app, "12-novo-servidor")
    S.act(app, "b", "up", "a")
    shot(app, "13-menu-servidor")
    S.act(app, "b", "b")
    ms.select_tab(4)
    ms.panel.sel = 0
    S.act(app, "a")
    shot(app, "14-menu-fonte")
    S.act(app, "b")

    # ---- Samba na pesquisa
    sp = search(app, ms, "annalog")
    shot(app, "15-pesquisa-duas-fontes")

    # ---- Downloads: pergunta de extração, progresso, instalado
    zbuf = io.BytesIO()
    with zipfile.ZipFile(zbuf, "w") as z:
        z.writestr("Annalog (World).nes", net.get(ANNALOG).body)
        z.writestr("LEIA-ME.txt", b"exemplo")
    srv = slow_server({"annalog.zip": zbuf.getvalue(), "annalog.nes": net.get(ANNALOG).body * 6})
    port = srv.server_address[1]
    from retrohub.ui.screens.extract_policy import set_policy
    set_policy(app, "nes", "ask")
    base = sp.results[0]
    zrow = {"id": 0, "source_id": 90, "ext_id": "docs-zip", "source_name": ("Exemplo (servidor local)" if LANG == "pt" else "Example (local server)"),
            "title": "Annalog", "platform": "nes", "extra": "{}",
            "uris": '["http://127.0.0.1:%d/annalog.zip"]' % port}
    zres = GameResult([Option(zrow)])
    zres.extra.update(base.extra)
    from retrohub.ui.screens.game_screen import GameScreen
    app.push(GameScreen(app, zres))
    S.act(app, "a")
    shot(app, "16-pergunta-extrair")
    S.act(app, "b", "b")

    prow = dict(zrow, ext_id="docs-big", title="Annalog",
                uris='["http://127.0.0.1:%d/annalog.nes"]' % port)
    pres = GameResult([Option(prow)])
    pres.extra.update(base.extra)
    pres._covers = None
    from retrohub.ui.cards import covers_of
    did = app.downloads.enqueue(pres.options[0], pres, cover_urls=covers_of(base))
    ms.select_tab(3)
    t = time.time()
    while (app.downloads.live.get(did) is None or app.downloads.live[did].received < 600000) and time.time() - t < 30:
        S.pump(app, 0.2)
    ms.panel.refresh()
    shot(app, "17-downloads-progresso")
    app.downloads.cancel(did)
    S.pump(app, 1)
    for r in app.downloads.rows():
        app.downloads.remove(r["id"])

    # download real do Homebrew Hub, instalado automaticamente
    sp = search(app, ms, "annalog")
    hh = [r for r in sp.results if any(o.source_name == "Homebrew Hub" for o in r.options)][0]
    app.push(GameScreen(app, hh))
    S.act(app, "a")
    t = time.time()
    while app.downloads.active_count() and time.time() - t < 60:
        S.pump(app, 0.3)
    S.pump(app, 0.5)
    shot(app, "18-jogo-instalado")
    S.act(app, "b")
    ms.select_tab(3)
    ms.panel.refresh()
    ms.panel.sel = 0
    shot(app, "19-downloads-instalado")
    S.act(app, "a")
    shot(app, "20-menu-download")
    S.act(app, "b")
    srv.shutdown()

    # ---- Ajustes
    ms.select_tab(5)
    ms.panel.menu.sel = 0
    shot(app, "21-ajustes")
    open_setting(app, ms, "Pastas de ROMs")
    shot(app, "22-pastas-de-roms")
    S.act(app, "up", "a")
    shot(app, "23-detalhes-da-pasta")
    S.act(app, "b", "b")
    open_setting(app, ms, "Arquivos compactados (.zip/.7z)")
    shot(app, "24-arquivos-compactados")
    S.act(app, "b")
    open_setting(app, ms, "Cache de imagens")
    shot(app, "25-cache-de-imagens")
    S.act(app, "b")
    open_setting(app, ms, "Informações do sistema")
    shot(app, "26-informacoes-do-sistema")
    S.act(app, "b")

    # ---- Controles: assistente (controle simulado) e teste
    from retrohub.ui.screens.controller import ControllerWizard, InputTest

    class FakeDev(object):
        name, guid, iid, ctrl, raw_map, mode = "GO-Super Gamepad", "docs", 77, None, None, "x"

        def close(self):
            pass
    dev = FakeDev()
    app.input.devices[77] = dev
    wiz = ControllerWizard(app, dev, first_run=True)
    app.push(wiz)
    for b in (8, 9, 10, 11):
        app.input.raw_listener(dev, "button", b, 1)
        app.input.raw_listener(dev, "button", b, 0)
    S.pump(app, 0.4)
    shot(app, "27-configurar-controle")
    app.pop()
    app.push(InputTest(app))
    for kind, idx, val, action in (("button", 1, 1, "a"), ("button", 1, 0, None), ("button", 0, 1, "b"),
                                   ("button", 0, 0, None), ("button", 11, 1, "right"), ("button", 11, 0, None),
                                   ("axis", 1, -31000, None), ("button", 4, 1, "l1")):
        app.input.raw_listener(dev, kind, idx, val)
        if action:
            app._dispatch("press", action)
    S.pump(app, 0.3)
    shot(app, "28-teste-de-controle")
    app.pop()
    del app.input.devices[77]
    app.config.set("joy_maps", {})

    # ---- Temas
    for name in ("escuro", "ondas", "neon"):
        app.set_theme(name)
        ms.select_tab(1)
        S.pump(app, 0.8)
        shot(app, "29-tema-%s" % name)
    app.set_theme("matrix")

    # ---- Escolha de idioma
    from retrohub.ui.screens.language_screen import LanguageScreen
    ls = LanguageScreen(app, first_run=True)
    ls.sel = 0 if LANG == "pt" else 1
    app.push(ls)
    shot(app, "31-idioma")
    app.pop()

    # ---- Sair (pergunta para reiniciar o EmulationStation)
    ms.select_tab(0)
    app.installed_session = max(1, app.installed_session)
    app.confirm_quit()
    S.act(app, "right", "a")
    shot(app, "30-reiniciar-es")

    # limpeza: desinstala o que foi instalado para as fotos
    for r in app.downloads.rows():
        if r["status"] == "installed":
            app.downloads.uninstall(r["id"])
        app.downloads.remove(r["id"])
    app.running = True
    app.shutdown()
    print("capturas em", S.OUT)


if __name__ == "__main__":
    main()
