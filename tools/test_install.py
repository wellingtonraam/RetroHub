"""Testes do instalador (formatos, extração, conflitos, desinstalação).

Uso: .dev\\venv\\Scripts\\python.exe tools\\test_install.py
Cria tudo em .dev\\tmp\\insttest (arquivos de teste gerados na hora, não são ROMs).
"""
import gzip
import json
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app")]

from retrohub import installer  # noqa: E402
from retrohub.platforms import BY_ID, PlatformFolder  # noqa: E402

WORK = os.path.join(ROOT, ".dev", "tmp", "insttest")
ROMS = os.path.join(WORK, "roms")
STAGE = os.path.join(ROMS, ".retrohub", "downloads")

EXTS = {
    "gb": [".gb", ".zip", ".7z"], "gbc": [".gbc", ".gb", ".zip", ".7z"], "gba": [".gba", ".zip", ".7z"],
    "nes": [".nes", ".zip", ".7z"], "psx": [".cue", ".chd", ".pbp", ".m3u"], "arcade": [".zip"],
}


class Plats(object):
    def __init__(self):
        self.f = {}
        for pid, exts in EXTS.items():
            pf = PlatformFolder(BY_ID[pid])
            pf.path = os.path.join(ROMS, pid)
            pf.extensions = exts
            os.makedirs(pf.path, exist_ok=True)
            self.f[pid] = pf

    def get(self, pid):
        return self.f.get(pid)


def blob(n, seed=1):
    return bytes(((i * 31 + seed) & 0xFF) for i in range(n))


def make(name, data):
    p = os.path.join(STAGE, name)
    with open(p, "wb") as f:
        f.write(data)
    return p


def make_zip(name, files):
    p = os.path.join(STAGE, name)
    with zipfile.ZipFile(p, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return p


def run(path, title, platform, rename=False, extract=True):
    return installer.install(path, os.path.basename(path), title, platform, PL, STAGE, rename=rename,
                             extract=extract)


def rel(p):
    return os.path.relpath(p, ROMS).replace("\\", "/")


PL = None


def main():
    global PL
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(STAGE)
    PL = Plats()
    ok = 0

    paths, note, already = run(make("Jogo A (World).gb", blob(32768)), "Jogo A", "gb")
    assert [rel(p) for p in paths] == ["gb/Jogo A (World).gb"], paths
    print("1 ok  ROM solta instalada como está ->", rel(paths[0])); ok += 1

    z = make_zip("jogob.zip", {"Jogo B/Jogo B (World).gba": blob(65536, 2), "Jogo B/LEIA-ME.txt": b"oi",
                               "__MACOSX/._x": b"", "../fora.gba": b"mal"})
    paths, note, _ = run(z, "Jogo B", "gba")
    assert [rel(p) for p in paths] == ["gba/Jogo B (World).gba"], paths
    assert not os.path.exists(os.path.join(ROMS, "fora.gba"))
    print("2 ok  zip com 1 ROM + leia-me: só a ROM extraída; '../' bloqueado ->", rel(paths[0])); ok += 1

    z = make_zip("discos.zip", {"Jogo C/Jogo C.cue": b"FILE x", "Jogo C/Jogo C (Track 1).bin": blob(1000, 3),
                                "Jogo C/Jogo C (Track 2).bin": blob(1000, 4)})
    paths, note, _ = run(z, "Jogo C (USA)", "psx")
    assert sorted(rel(p) for p in paths) == ["psx/Jogo C/Jogo C (Track 1).bin", "psx/Jogo C/Jogo C (Track 2).bin",
                                             "psx/Jogo C/Jogo C.cue"], paths
    print("3 ok  vários arquivos (cue+bin) em subpasta:", note); ok += 1

    exe = installer.seven_zip()
    if exe:
        src = os.path.join(WORK, "Jogo D (World).gba")
        with open(src, "wb") as f:
            f.write(blob(40000, 5))
        p7 = os.path.join(STAGE, "jogod.7z")
        subprocess.run([exe, "a", "-bd", p7, src], stdout=subprocess.DEVNULL, check=True)
        paths, note, _ = run(p7, "Jogo D", "gba")
        assert [rel(p) for p in paths] == ["gba/Jogo D (World).gba"], paths
        print("4 ok  .7z extraído com", os.path.basename(exe), "->", rel(paths[0])); ok += 1
    else:
        print("4 --  7-Zip não encontrado; teste de .7z pulado")

    gz = os.path.join(STAGE, "7-Jogo E (World).nes.gz")
    with gzip.open(gz, "wb") as f:
        f.write(blob(24576, 6))
    paths, note, _ = run(gz, "Jogo E", "nes")
    assert [rel(p) for p in paths] == ["nes/Jogo E (World).nes"], paths
    print("5 ok  .gz extraído ->", rel(paths[0])); ok += 1

    z = make_zip("romset.zip", {"a.rom": b"1", "b.rom": b"2"})
    paths, note, _ = run(z, "Romset", "arcade")
    assert [rel(p) for p in paths] == ["arcade/romset.zip"], paths
    print("6 ok  arcade mantém o zip:", note); ok += 1

    try:
        run(make("Jogo A (World).gb", blob(32768, 9)), "Jogo A", "gb")
        raise AssertionError("conflito não detectado")
    except installer.Conflict as e:
        print("7 ok  conflito detectado sem sobrescrever:", [rel(p) for p in e.paths]); ok += 1
    paths, note, _ = run(os.path.join(STAGE, "Jogo A (World).gb"), "Jogo A", "gb", rename=True)
    assert [rel(p) for p in paths] == ["gb/Jogo A (World) (2).gb"], paths
    print("8 ok  instalado com outro nome ->", rel(paths[0])); ok += 1

    paths, note, already = run(make("Jogo A (World).gb", blob(32768)), "Jogo A", "gb")
    assert already, note
    print("9 ok  mesmo conteúdo já instalado:", note); ok += 1

    paths, note, _ = run(make("Cor (World).gbc", blob(16384, 7)), "Cor", "gb")
    assert [rel(p) for p in paths] == ["gb/Cor (World).gbc"] or [rel(p) for p in paths] == ["gbc/Cor (World).gbc"]
    print("10 ok .gbc em item de GB ->", rel(paths[0]), note or ""); ok += 1

    try:
        run(make_zip("docs.zip", {"manual.pdf": b"x", "leia.txt": b"y"}), "Docs", "nes")
        raise AssertionError("zip só com documentos aceito")
    except installer.InstallError as e:
        print("11 ok zip sem jogo recusado:", e); ok += 1

    try:
        run(make("coisa.exe", b"MZ"), "Coisa", "nes")
        raise AssertionError("extensão errada aceita")
    except installer.InstallError as e:
        print("12 ok extensão não aceita:", e); ok += 1

    # política de extração
    z = make_zip("jogof.zip", {"Jogo F (World).gba": blob(5000, 11), "leia.txt": b"x"})
    try:
        run(z, "Jogo F", "gba", extract=None)
        raise AssertionError("não perguntou")
    except installer.NeedsChoice as e:
        print("13 ok sem política: pergunta (zip; GBA aceita zip = %s)" % e.accepts_archive); ok += 1
    paths, note, _ = run(z, "Jogo F", "gba", extract=False)
    assert [rel(p) for p in paths] == ["gba/jogof.zip"], paths
    print("14 ok manter compactado ->", rel(paths[0]), note); ok += 1
    z = make_zip("discos2.zip", {"Jogo G.cue": b"FILE", "Jogo G.bin": blob(100, 12)})
    try:
        run(z, "Jogo G", "psx", extract=False)
        raise AssertionError("manteve zip numa plataforma que não aceita")
    except installer.InstallError as e:
        print("15 ok PS1 não aceita zip, recusa manter compactado:", e); ok += 1

    print("\n%d testes passaram" % ok)
    print("estrutura final:")
    for dp, dn, fn in os.walk(ROMS):
        if ".retrohub" in dp:
            continue
        for n in sorted(fn):
            print("   ", rel(os.path.join(dp, n)))


if __name__ == "__main__":
    main()
