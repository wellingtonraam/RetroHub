"""Capturas de cada tema (Início, Explorar, página do jogo, teclado) em .dev/snapshots/temas.

Uso: .dev\\venv\\Scripts\\python.exe tools\\theme_shots.py   (usa os dados já sincronizados do simulador)
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app"), os.path.join(ROOT, "tools")]
os.environ["RETROHUB_SIM"] = "1"
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import snapshot as S  # noqa: E402
from retrohub.app import App, _setup_logging  # noqa: E402
from retrohub.env import Env  # noqa: E402
from retrohub.ui import theme as T  # noqa: E402
from retrohub.ui.screens.main import MainScreen  # noqa: E402

S.OUT = os.path.join(ROOT, ".dev", "snapshots", "temas")


def main():
    os.makedirs(S.OUT, exist_ok=True)
    env = Env(os.path.join(ROOT, "app"))
    _setup_logging(env)
    app = App(env)
    original = T.CURRENT
    app.push(MainScreen(app))
    ms = app.top
    S.pump(app, 1)
    S.wait_images(app, 6)
    for name in T.ORDER:
        app.set_theme(name)
        ms.select_tab(0)
        ms.panel.row = 1
        S.pump(app, 0.5)
        S.wait_images(app, 3)
        S.snap(app, "%s-1-inicio" % name)
        ms.select_tab(1)
        S.pump(app, 1)
        S.wait_images(app, 4)
        S.snap(app, "%s-2-explorar" % name)
        S.act(app, "a")
        S.wait_images(app, 4)
        S.snap(app, "%s-3-jogo" % name)
        S.act(app, "b")
        ms.select_tab(2)
        S.act(app, "a")
        S.snap(app, "%s-4-teclado" % name)
        S.act(app, "select")
    app.set_theme(original)
    t = time.monotonic()
    for _ in range(60):
        app._draw()
    print("desenho médio com fundo texturizado: %.2f ms" % ((time.monotonic() - t) * 1000 / 60))
    app.shutdown()


if __name__ == "__main__":
    main()
