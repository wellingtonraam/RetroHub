"""Capturas das telas de Samba no simulador (servidor de teste: \\\\localhost\\D$, pasta .dev\\sim\\nas).

Uso: .dev\\venv\\Scripts\\python.exe tools\\smb_shots.py   (rode antes tools\\test_smb.py para criar o NAS)
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app"), os.path.join(ROOT, "tools")]
os.environ["RETROHUB_SIM"] = "1"
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import snapshot as S  # noqa: E402
from retrohub import smb  # noqa: E402
from retrohub.app import App, _setup_logging  # noqa: E402
from retrohub.env import Env  # noqa: E402
from retrohub.ui.screens.main import MainScreen  # noqa: E402

S.OUT = os.path.join(ROOT, ".dev", "snapshots", "samba")


def main():
    os.makedirs(S.OUT, exist_ok=True)
    env = Env(os.path.join(ROOT, "app"))
    _setup_logging(env)
    app = App(env)
    nas = os.path.relpath(os.path.join(ROOT, ".dev", "sim", "nas"), "D:\\").replace("\\", "/")
    server = smb.Server(name="Meu PC (teste)", host="localhost", share="D$/" + nas)
    app.smb.save(server)
    for s in app.store.sources():
        if s["kind"] == "smb":
            app.sources.remove(s["id"])
    app.push(MainScreen(app))
    ms = app.top
    ms.select_tab(4)
    S.pump(app, 0.5)
    S.act(app, "x")
    S.snap(app, "1-adicionar")
    S.act(app, "a")                       # Servidor Samba
    S.snap(app, "2-servidores")
    S.act(app, "a")                       # primeiro servidor
    S.snap(app, "3-menu-servidor")
    S.act(app, "a")                       # usar como fonte
    S.wait_sync(app)
    S.pump(app, 1)
    ms.panel.refresh()
    S.snap(app, "4-fontes-com-samba")
    ms.select_tab(2)
    sp = ms.panel
    sp.focus = "field"
    S.act(app, "a")
    for _ in range(12):
        app._dispatch("press", "b")
    S.type_text(app, "rpg")
    S.act(app, "start")
    while sp.busy:
        S.pump(app, 0.1)
    S.wait_images(app, 6)
    S.snap(app, "5-pesquisa-samba")
    S.act(app, "a")
    S.wait_images(app, 4)
    S.snap(app, "6-jogo-samba")
    S.act(app, "b")
    ms.select_tab(4)
    S.act(app, "x", "a", "down", "a")     # Novo servidor
    S.snap(app, "7-novo-servidor")
    app.shutdown()


if __name__ == "__main__":
    main()
