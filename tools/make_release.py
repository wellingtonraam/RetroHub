"""Monta o pacote de release: .dev/dist/RetroHub-v<versão>.zip

O zip é feito para ser extraído direto em /roms/tools/ do console:
    RetroHub.sh            lançador (aparece em Opções → Tools)
    RetroHub/              aplicativo
    RetroHub-Probe.sh      sondagem opcional do sistema
    LEIA-ME.txt / README.txt

Usa os arquivos do commit atual (git archive), então nada local ou não commitado entra.
Uso: .dev\\venv\\Scripts\\python.exe tools\\make_release.py
"""
import hashlib
import io
import os
import re
import subprocess
import sys
import tarfile
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, ".dev", "dist")

README_PT = """RetroHub {v}
==============

Instalação
1. Extraia este zip dentro da pasta /roms/tools/ do console
   (ou /roms2/tools/ se você usa dois cartões). Devem ficar:
     /roms/tools/RetroHub.sh
     /roms/tools/RetroHub/
2. No EmulationStation: Start -> Opções -> Tools -> RetroHub.
3. Na primeira vez, escolha o idioma e, se pedir, configure o controle.

Opcional: RetroHub-Probe.sh gera /roms/tools/retrohub-probe.txt com
informações do sistema (útil para relatar problemas).

Tutorial com fotos: https://github.com/wellingtonraam/RetroHub/blob/main/docs/TUTORIAL.md
Licença: MIT (veja RetroHub/LICENSE).
"""

README_EN = """RetroHub {v}
==============

Install
1. Extract this zip inside the console's /roms/tools/ folder
   (or /roms2/tools/ if you use two SD cards). You should end up with:
     /roms/tools/RetroHub.sh
     /roms/tools/RetroHub/
2. In EmulationStation: Start -> Options -> Tools -> RetroHub.
3. On first run, pick your language and, if asked, set up the controller.

Optional: RetroHub-Probe.sh creates /roms/tools/retrohub-probe.txt with
system information (useful when reporting problems).

Tutorial with screenshots: https://github.com/wellingtonraam/RetroHub/blob/main/docs/TUTORIAL.en.md
License: MIT (see RetroHub/LICENSE).
"""


def version():
    src = io.open(os.path.join(ROOT, "app", "retrohub", "__init__.py"), encoding="utf-8").read()
    return re.search(r'VERSION = "([^"]+)"', src).group(1)


def git_files():
    """Arquivos do commit atual (HEAD) como {caminho: bytes}."""
    data = subprocess.run(["git", "-C", ROOT, "archive", "--format=tar", "HEAD"],
                          stdout=subprocess.PIPE, check=True).stdout
    out = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        for m in tar.getmembers():
            if m.isfile():
                out[m.name] = tar.extractfile(m).read()
    return out


def add(z, arcname, data, executable=False):
    info = zipfile.ZipInfo(arcname, date_time=time.localtime()[:6])
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3                                      # atributos Unix
    info.external_attr = (0o100755 if executable else 0o100644) << 16
    z.writestr(info, data)


def main():
    if subprocess.run(["git", "-C", ROOT, "status", "--porcelain"], stdout=subprocess.PIPE).stdout.strip():
        print("aviso: há alterações não commitadas; o pacote usa só o que está commitado (HEAD)")
    v = version()
    files = git_files()
    os.makedirs(DIST, exist_ok=True)
    path = os.path.join(DIST, "RetroHub-v%s.zip" % v)
    n = 0
    with zipfile.ZipFile(path, "w") as z:
        for name, data in sorted(files.items()):
            if name.startswith("app/"):
                rel = name[len("app/"):]
                if "__pycache__" in rel or rel.endswith(".pyc"):
                    continue
                add(z, "RetroHub/" + rel, data)
                n += 1
        add(z, "RetroHub/LICENSE", files["LICENSE"])
        for src, dst in (("launcher/RetroHub.sh", "RetroHub.sh"), ("tools/probe/RetroHub-Probe.sh", "RetroHub-Probe.sh")):
            data = files[src].replace(b"\r\n", b"\n")
            add(z, dst, data, executable=True)
        add(z, "LEIA-ME.txt", README_PT.format(v=v).encode("utf-8"))
        add(z, "README.txt", README_EN.format(v=v).encode("utf-8"))
    digest = hashlib.sha256(open(path, "rb").read()).hexdigest()
    with open(path + ".sha256", "w") as f:
        f.write("%s  %s\n" % (digest, os.path.basename(path)))
    print("pacote: %s" % path)
    print("arquivos do app: %d · tamanho: %.1f MB" % (n, os.path.getsize(path) / 1048576.0))
    print("sha256: %s" % digest)


if __name__ == "__main__":
    sys.exit(main())
