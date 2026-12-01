"""Testes do gerenciador de downloads com um servidor HTTP local (Range, lentidão, sem Range)
e um download real do Homebrew Hub.

Uso: .dev\\venv\\Scripts\\python.exe tools\\test_downloads.py
Tudo é criado em .dev\\tmp\\dltest.
"""
import hashlib
import json
import http.server
import os
import shutil
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app")]

from retrohub.downloads import DownloadManager  # noqa: E402
from retrohub.store import Store  # noqa: E402

WORK = os.path.join(ROOT, ".dev", "tmp", "dltest")
DATA = os.urandom(6 * 1024 * 1024)
SHA1 = hashlib.sha1(DATA).hexdigest()


class Handler(http.server.BaseHTTPRequestHandler):
    slow = False
    ranges = True

    def log_message(self, *a):
        pass

    payload = None

    def do_GET(self):
        data = Handler.payload or DATA
        start = 0
        rng = self.headers.get("Range")
        if rng and Handler.ranges:
            start = int(rng.split("=")[1].split("-")[0])
            self.send_response(206)
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, len(data) - 1, len(data)))
        else:
            self.send_response(200)
        if Handler.ranges:
            self.send_header("Accept-Ranges", "bytes")
        self.send_header("ETag", '"v1"')
        self.send_header("Content-Length", str(len(data) - start))
        self.end_headers()
        pos = start
        try:
            while pos < len(data):
                chunk = data[pos:pos + 64 * 1024]
                self.wfile.write(chunk)
                pos += len(chunk)
                if Handler.slow:
                    time.sleep(0.02)
        except (ConnectionError, OSError):
            pass


class Opt(object):
    def __init__(self, uri, sha1=None, ext="x", size=None):
        self.source_id, self.ext_id, self.source_name = 1, ext, "teste"
        self.uris, self.file_size, self.crc32, self.md5, self.sha1 = [uri], size, None, None, sha1
        self.extra = {}


class Res(object):
    def __init__(self, title, platform="gba"):
        self.title, self.platform = title, platform


class PF(object):
    def __init__(self, path):
        self.path, self.exists, self.writable, self.extensions = path, True, True, [".gba", ".zip"]
        self.platform = type("P", (), {"name": "GBA"})()


class Plats(object):
    def __init__(self, path):
        self.pf = PF(path)

    def get(self, pid):
        return self.pf


class Env(object):
    def __init__(self, roms):
        self.rom_roots = [roms]


def wait(dm, did, statuses, timeout=60):
    t = time.time()
    while time.time() - t < timeout:
        r = dm.get(did)
        if r["status"] in statuses:
            return r
        time.sleep(0.05)
    raise AssertionError("timeout esperando %s (status %s)" % (statuses, dm.get(did)["status"]))


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    roms = os.path.join(WORK, "roms")
    gba = os.path.join(roms, "gba")
    os.makedirs(gba)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = "http://127.0.0.1:%d/jogo-teste.gba" % srv.server_address[1]

    store = Store(WORK)
    dm = DownloadManager(store, Env(roms), Plats(gba), auto_install=lambda: False)
    ok = 0

    # 1. download completo com checksum correto
    did = dm.enqueue(Opt(url, SHA1, "a"), Res("Teste A"))
    r = wait(dm, did, ("completed", "failed"))
    assert r["status"] == "completed" and r["verified"] == 1, r
    assert r["final_path"].startswith(os.path.join(roms, ".retrohub", "downloads")), r["final_path"]
    assert hashlib.sha1(open(r["final_path"], "rb").read()).hexdigest() == SHA1
    print("1 ok  download completo + SHA1 conferido ->", os.path.relpath(r["final_path"], WORK)); ok += 1

    # 2. duplicado é recusado enquanto ativo; concluído pode baixar de novo
    Handler.slow = True
    did = dm.enqueue(Opt(url, SHA1, "b"), Res("Teste B"))
    try:
        dm.enqueue(Opt(url, SHA1, "b"), Res("Teste B"))
        raise AssertionError("duplicado aceito")
    except ValueError as e:
        print("2 ok  duplicado recusado:", e); ok += 1

    # 3. pausa no meio e retomada (Range) com hash correto
    while (dm.live.get(did) and dm.live[did].received or 0) < 1024 * 1024:
        time.sleep(0.02)
    dm.pause(did)
    r = wait(dm, did, ("paused",))
    part = r["part_path"]
    got = os.path.getsize(part)
    assert 0 < got < len(DATA), got
    Handler.slow = False
    dm.resume(did)
    r = wait(dm, did, ("completed", "failed"))
    assert r["status"] == "completed" and r["verified"] == 1, r
    print("3 ok  pausado em %d KB, retomado com Range, SHA1 confere" % (got // 1024)); ok += 1

    # 4. cancelar apaga o parcial
    Handler.slow = True
    did = dm.enqueue(Opt(url, SHA1, "c"), Res("Teste C"))
    while (dm.live.get(did) and dm.live[did].received or 0) < 512 * 1024:
        time.sleep(0.02)
    part = dm.get(did)["part_path"]
    dm.cancel(did)
    r = wait(dm, did, ("canceled",))
    assert not os.path.exists(part)
    print("4 ok  cancelado e parcial removido"); ok += 1

    # 5. checksum errado: falha e descarta
    Handler.slow = False
    did = dm.enqueue(Opt(url, "0" * 40, "d"), Res("Teste D"))
    r = wait(dm, did, ("completed", "failed"))
    assert r["status"] == "failed" and "Checksum" in r["error"], r
    print("5 ok  checksum errado detectado:", r["error"][:60]); ok += 1

    # 6. servidor sem Range: retomada recomeça do zero e termina certo
    Handler.slow = True
    did = dm.enqueue(Opt(url, SHA1, "e"), Res("Teste E"))
    while (dm.live.get(did) and dm.live[did].received or 0) < 1024 * 1024:
        time.sleep(0.02)
    dm.pause(did)
    wait(dm, did, ("paused",))
    Handler.ranges = False
    Handler.slow = False
    dm.resume(did)
    r = wait(dm, did, ("completed", "failed"))
    assert r["status"] == "completed" and r["verified"] == 1, r
    Handler.ranges = True
    print("6 ok  servidor sem Range: recomeçou e terminou com SHA1 certo"); ok += 1

    # 7. app fechado no meio: novo gerenciador continua de onde parou
    Handler.slow = True
    did = dm.enqueue(Opt(url, SHA1, "f"), Res("Teste F"))
    while (dm.live.get(did) and dm.live[did].received or 0) < 1024 * 1024:
        time.sleep(0.02)
    dm.shutdown()
    time.sleep(1.0)
    before = os.path.getsize(dm.get(did)["part_path"])
    Handler.slow = False
    dm2 = DownloadManager(store, Env(roms), Plats(gba), auto_install=lambda: False)
    r = wait(dm2, did, ("completed", "failed"))
    assert r["status"] == "completed" and r["verified"] == 1, r
    print("7 ok  reaberto: continuou de %d KB e terminou" % (before // 1024)); ok += 1

    # 8. sem espaço: falha antes de baixar
    real = shutil.disk_usage

    class Fake(object):
        free = 1024
    shutil.disk_usage = lambda p: Fake()
    did = dm2.enqueue(Opt(url, SHA1, "g"), Res("Teste G"))
    r = wait(dm2, did, ("completed", "failed"))
    shutil.disk_usage = real
    assert r["status"] == "failed" and "Espaço" in r["error"], r
    print("8 ok  falta de espaço:", r["error"]); ok += 1

    # 9. download real do Homebrew Hub (homebrew livre)
    hh = "https://hh3.gbdev.io/static/database-gb/entries/rpg-dice/diceroller.gb"
    did = dm2.enqueue(Opt(hh, None, "h"), Res("RPG Dice", "gb"))
    r = wait(dm2, did, ("completed", "failed"), timeout=90)
    assert r["status"] == "completed", r
    print("9 ok  Homebrew Hub real: %s, %d bytes, sha1 %s (sem checksum na fonte)"
          % (os.path.basename(r["final_path"]), r["total"], r["got_sha1"][:12])); ok += 1

    # 10. instalação automática: arquivo solto vai para a pasta da plataforma
    dm2.auto_install = lambda: True
    did = dm2.enqueue(Opt(url, SHA1, "i"), Res("Teste I"))
    r = wait(dm2, did, ("installed", "failed", "install_failed", "awaiting_choice"))
    assert r["status"] == "installed", r
    inst = json.loads(r["installed_paths"])[0]
    assert os.path.dirname(inst) == gba and r["final_path"] is None, (inst, r["final_path"])
    print("10 ok instalado automaticamente ->", os.path.relpath(inst, WORK)); ok += 1

    # 11. compactado com política "perguntar": fica aguardando a escolha; depois instala extraindo
    import zipfile, io as _io
    buf = _io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("Jogo Z (World).gba", DATA[:100000])
        z.writestr("leia.txt", b"x")
    zdata = buf.getvalue()
    Handler.payload = zdata
    did = dm2.enqueue(Opt(url.replace("jogo-teste.gba", "jogo-z.zip"), None, "j"), Res("Jogo Z"))
    r = wait(dm2, did, ("awaiting_choice", "installed", "failed"))
    assert r["status"] == "awaiting_choice", r
    dm2.request_install(did, extract=True)
    r = wait(dm2, did, ("installed", "install_failed", "conflict"))
    assert r["status"] == "installed", r
    print("11 ok zip aguardou a escolha e foi extraído ->",
          [os.path.relpath(p, WORK) for p in json.loads(r["installed_paths"])]); ok += 1

    # 12. desinstalar apaga só o que foi instalado
    n = dm2.uninstall(did)
    assert n == 1 and not os.path.exists(os.path.join(gba, "Jogo Z (World).gba"))
    print("12 ok desinstalado (%d arquivo)" % n); ok += 1
    Handler.payload = None

    dm2.shutdown()
    srv.shutdown()
    print("\n%d/12 testes passaram" % ok)


if __name__ == "__main__":
    main()
