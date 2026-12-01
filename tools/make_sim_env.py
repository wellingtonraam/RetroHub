"""Cria o ambiente de teste do simulador em .dev/sim (fixture).

Imita a organização de um cartão ArkOS para exercitar a detecção de pastas:
- es_systems.cfg no formato do EmulationStation do ArkOS, com armadilhas reais
  ('&' sem escape em <command>, comentários, caminho com ~, sistemas duplicados);
- Mega Drive declarado como "genesis";
- Arcade em três pastas (arcade, fbneo, mame2003-plus);
- N64 declarado no es_systems mas sem pasta criada;
- NDS fora do es_systems, mas com pasta (testa a varredura).

Os arquivos de "jogo" criados são arquivos vazios com nomes de teste, só para a
contagem. Não são ROMs.

Uso: .dev\\venv\\Scripts\\python.exe tools\\make_sim_env.py [--reset]
"""
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SIM = os.path.join(ROOT, ".dev", "sim")
ROMS = os.path.join(SIM, "roms")
ETC = os.path.join(SIM, "etc", "emulationstation")

CMD = ("sudo perfmax %GOVERNOR% %ROM%; nice -n -19 /usr/local/bin/retroarch "
       "-L /home/ark/.config/retroarch/cores/{core}_libretro.so %ROM% && sudo perfnorm; sudo perfnorm")

SYSTEMS = [
    ("nes", "Nintendo Entertainment System", "nes", ".nes .NES .zip .ZIP .7z .7Z", "nes", "fceumm"),
    ("snes", "Super Nintendo", "snes", ".smc .SMC .sfc .SFC .fig .zip .ZIP .7z", "snes", "snes9x"),
    ("gb", "Game Boy", "gb", ".gb .GB .zip .ZIP .7z", "gb", "gambatte"),
    ("gbc", "Game Boy Color", "gbc", ".gbc .GBC .zip .ZIP .7z", "gbc", "gambatte"),
    ("gba", "Game Boy Advance", "gba", ".gba .GBA .zip .ZIP .7z", "gba", "mgba"),
    ("n64", "Nintendo 64", "n64", ".n64 .N64 .z64 .Z64 .v64 .zip .ZIP", "n64", "mupen64plus_next"),
    ("genesis", "Sega Genesis", "genesis", ".md .MD .gen .GEN .smd .bin .zip .ZIP .7z", "genesis", "genesis_plus_gx"),
    ("mastersystem", "Sega Master System", "mastersystem", ".sms .SMS .zip .ZIP", "mastersystem", "genesis_plus_gx"),
    ("psx", "Sony PlayStation", "psx", ".cue .CUE .chd .CHD .pbp .PBP .m3u .M3U", "psx", "pcsx_rearmed"),
    ("psp", "Sony PSP", "psp", ".iso .ISO .cso .CSO", "psp", "ppsspp"),
    ("arcade", "Arcade", "arcade", ".zip .ZIP", "arcade", "fbneo"),
    ("fbneo", "FinalBurn Neo", "fbneo", ".zip .ZIP", "arcade", "fbneo"),
    ("mame2003-plus", "MAME 2003-Plus", "mame2003-plus", ".zip .ZIP", "arcade", "mame2003_plus"),
    ("sgb", "Super Game Boy", "sgb", ".gb .gbc .zip", "snes", "mesen-s"),
]

MISSING_FOLDERS = {"n64"}
EXTRA_FOLDERS = ["nds", "bios", "ports", "tools"]

FILES = {
    "nes": ["Homebrew Teste A (World).nes", "Homebrew Teste B (World).zip", "leia-me.txt"],
    "gba": ["Demo Teste (World).gba", "Outro Teste (World).7z"],
    "psx": [os.path.join("Jogo Teste (Disco)", "Jogo Teste.m3u"), os.path.join("Jogo Teste (Disco)", "Jogo Teste.cue")],
    "nds": ["Teste DS (World).nds"],
    "arcade": ["teste.zip"],
    "genesis": [os.path.join("media", "images", "capa.png"), "Teste MD (World).md"],
}


def build(reset=False):
    if reset and os.path.isdir(SIM):
        for sub in ("roms", "etc"):
            shutil.rmtree(os.path.join(SIM, sub), ignore_errors=True)
    os.makedirs(ETC, exist_ok=True)
    os.makedirs(ROMS, exist_ok=True)

    parts = ["<?xml version=\"1.0\"?>", "<!-- fixture do simulador do RetroHub (formato ArkOS) -->", "<systemList>"]
    for name, full, folder, exts, platform, core in SYSTEMS:
        path = os.path.join(ROMS, folder)
        parts.append("""  <system>
    <name>%s</name>
    <fullname>%s</fullname>
    <path>%s</path>
    <extension>%s</extension>
    <command>%s</command>
    <platform>%s</platform>
    <theme>%s</theme>
  </system>""" % (name, full, path, exts, CMD.format(core=core), platform, name))
        if name not in MISSING_FOLDERS:
            os.makedirs(path, exist_ok=True)
    parts.append("  <!-- <system><name>desativado</name><path>/roms/x</path></system> -->")
    parts.append("</systemList>")
    with open(os.path.join(ETC, "es_systems.cfg"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n")

    # Fonte JSON de exemplo (formato Hydra + extensões RetroHub) apontando para um
    # homebrew livre do Homebrew Hub, para testar fonte local e agrupamento.
    import json
    tools = os.path.join(ROMS, "tools")
    os.makedirs(tools, exist_ok=True)
    example = {
        "name": "Fonte de exemplo (local)",
        "downloads": [{
            "title": "RPG Dice (World)",
            "uris": ["https://hh3.gbdev.io/static/database-gb/entries/rpg-dice/diceroller.gb"],
            "fileSize": "32 KB",
            "uploadDate": "2026-11-01T00:00:00Z",
            "platform": "gb",
        }, {
            # Nome no padrão No-Intro para testar o catálogo libretro (ano, gênero, capa).
            # O arquivo apontado é o mesmo homebrew livre acima, não a ROM comercial.
            "title": "Tetris (World) (Rev 1)",
            "uris": ["https://hh3.gbdev.io/static/database-gb/entries/rpg-dice/diceroller.gb"],
            "platform": "gb",
        }],
    }
    with open(os.path.join(tools, "fonte-exemplo.json"), "w", encoding="utf-8") as f:
        json.dump(example, f, ensure_ascii=False, indent=2)

    for folder in EXTRA_FOLDERS:
        os.makedirs(os.path.join(ROMS, folder), exist_ok=True)
    for folder, names in FILES.items():
        for n in names:
            p = os.path.join(ROMS, folder, n)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            if not os.path.exists(p):
                open(p, "wb").close()
    print("ambiente do simulador pronto em", SIM)


if __name__ == "__main__":
    build(reset="--reset" in sys.argv)
