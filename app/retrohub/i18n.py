"""Idiomas do RetroHub (português e inglês).

O código é escrito em português; o catálogo (lang_en.py) traduz para inglês.

- _(texto): traduz um texto (use antes de formatar: _("%d jogos") % n).
- tr(texto): o mesmo, usado pela camada de desenho; todo texto desenhado passa
  por aqui, então textos fixos (constantes, rótulos) não precisam de _().
- Textos sem tradução aparecem como estão (nunca quebra a tela).
"""
import locale
import os

LANGUAGES = [("pt", "Português"), ("en", "English")]
_current = "pt"
_catalog = {}


def detect():
    """Idioma do sistema: pt se o ambiente for português, senão en."""
    for var in ("LC_ALL", "LC_MESSAGES", "LANG", "LANGUAGE"):
        v = os.environ.get(var, "")
        if v and v not in ("C", "POSIX") and not v.startswith("C."):
            return "pt" if v.lower().startswith("pt") else "en"
    try:
        loc = locale.getdefaultlocale()[0] or ""
    except Exception:
        loc = ""
    return "pt" if loc.lower().startswith("pt") else "en"


def set_language(code):
    global _current, _catalog
    _current = code if code in dict(LANGUAGES) else "pt"
    if _current == "en":
        from . import lang_en
        _catalog = lang_en.EN
    else:
        _catalog = {}


def current():
    return _current


def tr(text):
    if not _catalog or not text:
        return text
    return _catalog.get(text, text)


_ = tr


def plural(n, one, many):
    """plural(3, "%d jogo", "%d jogos") -> "3 jogos" (traduzido)."""
    return tr(one if n == 1 else many) % n
