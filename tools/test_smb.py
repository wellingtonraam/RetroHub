"""Testes da fonte Samba.

1. Leitura da saída do smbclient (formato real de `recurse ON; ls`).
2. Importação do servers.conf do SMBrowser.
3. SMB de verdade no PC: \\\\localhost\\D$ (compartilhamento administrativo do próprio
   Windows) servindo .dev\\sim\\nas como se fosse um servidor de ROMs:
   sincroniza, pesquisa, baixa (com retomada), instala e desinstala.

Os "jogos" do NAS de teste são homebrews livres do Homebrew Hub.
Uso: .dev\\venv\\Scripts\\python.exe tools\\test_smb.py
"""
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app")]

from retrohub import net, resolvers, search, smb  # noqa: E402
from retrohub.downloads import DownloadManager  # noqa: E402
from retrohub.platforms import BY_ID, PlatformFolder  # noqa: E402
from retrohub.sources import SourceManager  # noqa: E402
from retrohub.store import Store  # noqa: E402

WORK = os.path.join(ROOT, ".dev", "tmp", "smbtest")
NAS = os.path.join(ROOT, ".dev", "sim", "nas")

SAMPLE_LS = r"""  .                                   D        0  Mon Nov 30 10:00:00 2026
  ..                                  D        0  Mon Nov 30 10:00:00 2026
  Nintendo - Game Boy                 D        0  Mon Nov 30 10:00:00 2026
  gba                                 D        0  Mon Nov 30 10:00:00 2026
  leia-me.txt                         A       12  Mon Nov 30 10:00:00 2026

\Jogos\ROMs\Nintendo - Game Boy
  .                                   D        0  Mon Nov 30 10:00:00 2026
  ..                                  D        0  Mon Nov 30 10:00:00 2026
  RPG Dice (World).gb                 A    32768  Sun Nov  1 09:05:03 2026

\Jogos\ROMs\gba
  .                                   D        0  Mon Nov 30 10:00:00 2026
  Meu   Jogo  (Brazil).gba            A  4194304  Tue Nov 24 22:10:00 2026

		244157 blocks of size 4194304. 12345 blocks available
"""

HOMEBREW = [
    ("Nintendo - Game Boy", "RPG Dice (World).gb",
     "https://hh3.gbdev.io/static/database-gb/entries/rpg-dice/diceroller.gb"),
    ("nes", "Annalog (World).nes", "https://hh3.gbdev.io/static/database-nes/entries/annalog/annalog.nes"),
]


class Plats(object):
    def __init__(self, roms):
        self.f = {}
        for pid in ("gb", "nes", "gba"):
            pf = PlatformFolder(BY_ID[pid])
            pf.path = os.path.join(roms, pid)
            pf.extensions = BY_ID[pid].default_extensions
            os.makedirs(pf.path, exist_ok=True)
            self.f[pid] = pf

    def get(self, pid):
        return self.f.get(pid)


class Cfg(dict):
    def get(self, k, d=None):
        return dict.get(self, k, d)

    def set(self, k, v):
        self[k] = v


def main():
    ok = 0
    # 1. parser do smbclient
    entries = smb.parse_ls(SAMPLE_LS, "Jogos/ROMs")
    got = [(e.path, e.size) for e in entries]
    assert got == [("leia-me.txt", 12), ("Nintendo - Game Boy/RPG Dice (World).gb", 32768),
                   ("gba/Meu   Jogo  (Brazil).gba", 4194304)], got
    print("1 ok  saída do smbclient interpretada:", [p for p, _ in got])
    ok += 1

    # 2. importação do SMBrowser (arquivo de exemplo do próprio SMBrowser)
    example = os.path.join(os.path.dirname(ROOT), "SMBrowser", "smbrowser", "SMBrowser", "servers.conf")
    servers = smb.import_smbrowser([example])
    assert [(s.name, s.host, s.share, s.user) for s in servers] == [
        ("My PC", "192.168.1.50", "Games", "myuser"), ("NAS (guest)", "192.168.1.60", "Public", "")], servers
    print("2 ok  importados do SMBrowser:", [(s.name, s.host, s.share, s.user or "convidado") for s in servers])
    ok += 1

    # 3. SMB real via \\localhost\D$
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    for folder, name, url in HOMEBREW:
        d = os.path.join(NAS, folder)
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, name)
        if not os.path.exists(p):
            with open(p, "wb") as f:
                f.write(net.get(url).body)
    with open(os.path.join(NAS, "leia-me.txt"), "w") as f:
        f.write("pasta de teste")
    # pasta que não é de jogos: deve ser pulada sem nem ser listada
    os.makedirs(os.path.join(NAS, "Filmes", "Series"), exist_ok=True)
    for i in range(50):
        open(os.path.join(NAS, "Filmes", "Series", "episodio-%02d.mkv" % i), "wb").close()
    rel = os.path.relpath(NAS, "D:\\").replace("\\", "/")
    server = smb.Server(name="PC (teste)", host="localhost", share="D$/" + rel)
    cfg = Cfg()
    reg = smb.Registry(cfg)
    reg.save(server)
    resolvers.SMB_REGISTRY = reg
    smb.transport_for(server).test()
    print("3 ok  conexão SMB com //localhost/D$/%s" % rel)
    ok += 1

    st = Store(WORK)
    sm = SourceManager(st)
    sm.smb_registry = reg
    sid = sm.add(server.url())
    seen_dirs = []
    orig = smb.Unc.iter_recursive

    def spy(self, path, prefix="", check=None):
        seen_dirs.append(prefix)
        return orig(self, path, prefix, check)
    smb.Unc.iter_recursive = spy
    s = sm.sync(sid)
    smb.Unc.iter_recursive = orig
    assert s["status"] == "ok" and s["item_count"] == 2, s
    assert "Filmes" not in seen_dirs, seen_dirs
    print("    pastas lidas: %s (Filmes pulada); lotes gravados durante a leitura: %d" % (seen_dirs, sm.batches))
    res, _ = search.search(st, "")
    print("4 ok  fonte Samba sincronizada: %d ROMs (%s); ignorados: %d"
          % (s["item_count"], ", ".join("%s [%s]" % (r.title, r.platform) for r in res), s["skipped_count"]))
    ok += 1

    roms = os.path.join(WORK, "roms")
    plats = Plats(roms)

    class Env(object):
        rom_roots = [roms]
    dm = DownloadManager(st, Env(), plats)
    gb = [r for r in res if r.platform == "gb"][0]
    # simula um download interrompido: metade do arquivo já no .part
    did = dm.enqueue(gb.options[0], gb)
    r = None
    t = time.time()
    while time.time() - t < 30:
        r = dm.get(did)
        if r["status"] in ("installed", "failed", "install_failed", "awaiting_choice", "conflict"):
            break
        time.sleep(0.1)
    assert r["status"] == "installed", r
    paths = json.loads(r["installed_paths"])
    print("5 ok  copiado do Samba e instalado: %s (%s)" % (os.path.relpath(paths[0], WORK), r["got_sha1"][:12]))
    ok += 1

    # retomada: começa um .part pela metade e confere que termina com o mesmo SHA1
    nes = [x for x in res if x.platform == "nes"][0]
    src_file = os.path.join(NAS, "nes", "Annalog (World).nes")
    staging = dm.staging_dir_for(plats.get("nes").path)
    os.makedirs(staging, exist_ok=True)
    did = dm.enqueue(nes.options[0], nes)
    dm.pause(did)
    time.sleep(0.5)
    row = dm.get(did)
    part = os.path.join(staging, "%d-Annalog (World).nes.part" % did)
    with open(src_file, "rb") as f, open(part, "wb") as out:
        out.write(f.read(100000))
    dm._update(did, part_path=part, received=100000)
    dm.resume(did)
    t = time.time()
    while time.time() - t < 30:
        r = dm.get(did)
        if r["status"] in ("installed", "failed", "install_failed"):
            break
        time.sleep(0.1)
    import hashlib
    want = hashlib.sha1(open(src_file, "rb").read()).hexdigest()
    assert r["status"] == "installed" and r["got_sha1"] == want, r
    print("6 ok  retomado a partir de 100 KB; SHA1 confere com o original do servidor")
    ok += 1

    for row in dm.rows():
        dm.uninstall(row["id"])
    dm.shutdown()
    print("\n%d/6 testes passaram" % ok)


if __name__ == "__main__":
    main()
