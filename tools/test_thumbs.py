"""Testa a capa pelo nome do arquivo com índices reais (GB e SNES) e nomes de arquivo variados.

Uso: .dev\\venv\\Scripts\\python.exe tools\\test_thumbs.py
"""
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app")]

from retrohub.catalog import LIBRETRO_SYSTEMS  # noqa: E402
from retrohub.store import Store  # noqa: E402
from retrohub.thumbs import ThumbIndex  # noqa: E402

WORK = os.path.join(ROOT, ".dev", "tmp", "thumbtest")

CASES = [
    ("gb", "Tetris (W) (V1.1) [!].gb", "Tetris (World)"),
    ("gb", "super mario land.gb", "Super Mario Land (World)"),
    ("gb", "Pokemon - Red Version (USA, Europe).gb", "Pokemon - Red Version (USA, Europe)"),
    ("gb", "pokemon red.gb", "Pokemon - Red Version"),
    ("gb", "Legend of Zelda, The - Link's Awakening (U) (V1.2) [!].gb", "Legend of Zelda, The - Link's Awakening"),
    ("gb", "Kirby's Dream Land (E).gb", "Kirby's Dream Land (USA, Europe)"),
    ("snes", "Super Mario World (U) [!].smc", "Super Mario World (USA)"),
    ("snes", "zelda a link to the past.smc", "Legend of Zelda, The - A Link to the Past"),
    ("snes", "Final Fantasy III (U) (V1.1).smc", "Final Fantasy III (USA)"),
    ("snes", "Street Fighter 2 Turbo.sfc", "Street Fighter II Turbo"),
    ("snes", "Donkey Kong Country 2 - Diddy's Kong Quest (U) (V1.1).smc", "Donkey Kong Country 2"),
    ("snes", "Chrono Trigger (Brazil).sfc", "Chrono Trigger"),
    ("snes", "super metroid", "Super Metroid"),
    ("snes", "Top Gear (B).smc", "Top Gear"),
    ("snes", "arquivo qualquer sem jogo.smc", None),
]


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    idx = ThumbIndex(Store(WORK))
    for p in ("gb", "snes"):
        t = time.time()
        n = idx.fetch(p, LIBRETRO_SYSTEMS[p])
        print("índice %s: %d jogos com imagem (%.1f s)" % (p, n, time.time() - t))
    ok = 0
    t = time.time()
    for platform, filename, expect in CASES:
        title = os.path.splitext(filename)[0] if "." in filename[-5:] else filename
        hit = idx.match(platform, title)
        name = hit[0] if hit else None
        good = (name is None) if expect is None else (name is not None and name.startswith(expect))
        ok += good
        print("%s %-58s -> %s%s" % ("ok " if good else "XX ", filename[:58], name,
                                    " [%s]" % "".join(k for k, b in (("B", 1), ("T", 2), ("S", 4)) if hit[1] & b)
                                    if hit else ""))
    dt = (time.time() - t) / len(CASES) * 1000
    print("\n%d/%d corretos · %.1f ms por arquivo (inclui carregar o índice na 1ª vez)" % (ok, len(CASES), dt))


if __name__ == "__main__":
    main()
