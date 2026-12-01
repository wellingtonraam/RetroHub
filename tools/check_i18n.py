"""Confere a tradução: lista textos do código que não estão no catálogo inglês
e entradas cujos marcadores (%s, %d…) não batem.

Uso: .dev\\venv\\Scripts\\python.exe tools\\check_i18n.py
"""
import ast
import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app", "retrohub")
sys.path[:0] = [os.path.join(ROOT, "app")]
from retrohub.lang_en import EN  # noqa: E402

TECH = re.compile(r"^(Nintendo|Sega|Sony|FBNeo) - |://|^[A-Za-z0-9_]+$|^\^|\\s|^C:\\\\|RetroHub/%s|^(usa|japan),|"
                  r"^(protocol negotiation failed|Unable to connect|fonte %s: %s|EsSystem)")
SKIP_MODULE_CONSTS = {"input.py", "store.py", "env.py", "config.py", "tasks.py", "sysinfo.py", "i18n.py", "lang_en.py",
                      "thumbs.py", "catalog.py", "titles.py"}
SPEC = re.compile(r"%[-+ 0#]*\d*(?:\.\d+)?[sdfrx%]")


def strings():
    out = {}
    for dp, dn, fn in os.walk(APP):
        for name in fn:
            if not name.endswith(".py") or name in ("lang_en.py", "i18n.py"):
                continue
            p = os.path.join(dp, name)
            tree = ast.parse(io.open(p, encoding="utf-8").read())
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                    if node.func.id in ("_", "tr") and node.args and isinstance(node.args[0], ast.Constant):
                        out.setdefault(node.args[0].value, name)
                    if node.func.id == "plural":
                        for a in node.args[1:3]:
                            if isinstance(a, ast.Constant):
                                out.setdefault(a.value, name)
    return out


def main():
    found = strings()
    missing = [(s, f) for s, f in found.items()
               if isinstance(s, str) and s not in EN and not TECH.search(s) and re.search(r"[A-Za-zÀ-ÿ]{3,}", s)]
    bad = [(k, v) for k, v in EN.items() if sorted(SPEC.findall(k)) != sorted(SPEC.findall(v))]
    for s, f in sorted(missing, key=lambda x: x[1]):
        print("FALTA  %-28s %r" % (f, s))
    for k, v in bad:
        print("MARCADOR  %r -> %r" % (k, v))
    print("\n%d textos marcados no código · %d no catálogo · %d faltando · %d com marcador diferente"
          % (len(found), len(EN), len(missing), len(bad)))
    return 1 if (missing or bad) else 0


if __name__ == "__main__":
    sys.exit(main())
