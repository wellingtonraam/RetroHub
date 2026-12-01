"""Mede e testa a sincronização de fontes (rede real: Homebrew Hub).

- tempo até os primeiros jogos estarem pesquisáveis;
- tempo total da sincronização completa (paralela, keep-alive);
- incremental;
- remoção de itens que saíram da fonte (só no fim de uma completa);
- fonte JSON local entregue por lote.

Uso: .dev\\venv\\Scripts\\python.exe tools\\test_sync.py
"""
import json
import os
import shutil
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app", "vendor"), os.path.join(ROOT, "app")]

from retrohub import search  # noqa: E402
from retrohub.sources import SourceManager  # noqa: E402
from retrohub.store import Store  # noqa: E402

WORK = os.path.join(ROOT, ".dev", "tmp", "synctest")


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    os.makedirs(WORK)
    st = Store(WORK)
    sm = SourceManager(st)
    sm.ensure_defaults()
    sid = st.sources()[0]["id"]

    # observa, numa thread separada (como a interface), quando a pesquisa começa a ter resultados
    t0 = time.time()
    first = {}

    def watch():
        reader = Store(WORK)
        while "done" not in first:
            n = len(search.search(reader, "", limit=50)[0])
            if n and "t" not in first:
                first["t"] = time.time() - t0
                first["n"] = n
            time.sleep(0.1)
    w = threading.Thread(target=watch)
    w.start()
    s = sm.sync(sid, force_full=True)
    total = time.time() - t0
    first["done"] = True
    w.join()
    print("completa: %s, %d jogos em %.1f s; primeiros jogos pesquisáveis em %.1f s (%d visíveis)"
          % (s["status"], s["item_count"], total, first.get("t", -1), first.get("n", 0)))
    assert s["status"] == "ok" and s["item_count"] > 1000, s

    t = time.time()
    s = sm.sync(sid)
    print("incremental: %s, %d jogos em %.1f s" % (s["status"], s["item_count"], time.time() - t))

    # item que não existe mais na fonte some só ao fim de uma completa
    st.upsert_items(sid, [{"ext_id": "item-que-saiu", "title": "Saiu da fonte", "norm": "saiu da fonte",
                           "platform": "gb", "uris": ["https://example.invalid/x.gb"]}])
    s = sm.sync(sid)
    still = st.existing_ext_ids(sid, ["item-que-saiu"])
    assert still, "incremental não deveria remover"
    s = sm.sync(sid, force_full=True)
    gone = not st.existing_ext_ids(sid, ["item-que-saiu"])
    print("item que saiu da fonte: mantido na incremental, removido na completa = %s" % gone)
    assert gone

    # fonte JSON local grande, entregue em lotes
    big = {"name": "Lista grande de teste", "downloads": [
        {"title": "Item %05d (World)" % i, "uris": ["https://example.invalid/%d.gba" % i], "platform": "gba"}
        for i in range(12000)]}
    p = os.path.join(WORK, "grande.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(big, f)
    jid = sm.add(p)
    t = time.time()
    s = sm.sync(jid)
    print("JSON local: %s, %d itens em %.1f s (%d lotes gravados no total)"
          % (s["status"], s["item_count"], time.time() - t, sm.batches))
    assert s["item_count"] == 12000
    big["downloads"] = big["downloads"][:11000]
    with open(p, "w", encoding="utf-8") as f:
        json.dump(big, f)
    s = sm.sync(jid)
    print("JSON local sem 1000 itens: %d itens" % s["item_count"])
    assert s["item_count"] == 11000
    print("\nok")


if __name__ == "__main__":
    main()
