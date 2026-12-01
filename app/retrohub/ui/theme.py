"""Tema visual. Resolução lógica fixa de 1024x768 (tela do R36H/R46H).

Os temas seguem a identidade do OldBits (paletas Matrix, Escuro e Ondas):
pílulas na cor de destaque com texto escuro, superfícies em dois tons e um
fundo com textura (linhas diagonais ou ondas). "Neon" é o tema original do
RetroHub. Os módulos leem T.<COR> na hora de desenhar, então trocar o tema
(apply) vale imediatamente, sem reiniciar.
"""

W, H = 1024, 768


def _hex(h, a=255):
    h = h.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def a(color, alpha):
    """A mesma cor com outra opacidade."""
    return (color[0], color[1], color[2], alpha)


THEMES = {
    "matrix": {
        "label": "Matrix",
        "BG_TOP": _hex("183d0c"), "BG_BOTTOM": _hex("0a1f06"),
        "PANEL": _hex("173810"), "PANEL_HI": _hex("245019"), "SUNKEN": _hex("0c1d07"),
        "LINE": _hex("3d7522"), "TEXT": _hex("ecf8d6"), "MUTED": _hex("a3c784"), "DIM": _hex("6f8f58"),
        "ACCENT": _hex("b4e61e"), "ACCENT2": _hex("c6f03a"), "ON_ACCENT": _hex("0d2206"),
        "WARN": _hex("f5c623"), "OK": _hex("8fe03a"), "ERR": _hex("ff5a3c"),
        "PATTERN": "lines", "PATTERN_COLOR": (52, 110, 26, 97),
    },
    "escuro": {
        "label": "Escuro",
        "BG_TOP": _hex("0f121a"), "BG_BOTTOM": _hex("0b0d12"),
        "PANEL": _hex("151922"), "PANEL_HI": _hex("1d2230"), "SUNKEN": _hex("0b0d12"),
        "LINE": _hex("2a3142"), "TEXT": _hex("f2f4f8"), "MUTED": _hex("9aa3b5"), "DIM": _hex("6b7489"),
        "ACCENT": _hex("7c5cff"), "ACCENT2": _hex("a48bff"), "ON_ACCENT": _hex("ffffff"),
        "WARN": _hex("f5a623"), "OK": _hex("34c759"), "ERR": _hex("ff453a"),
        "PATTERN": None, "PATTERN_COLOR": (0, 0, 0, 0),
    },
    "ondas": {
        "label": "Ondas",
        "BG_TOP": _hex("1c4290"), "BG_BOTTOM": _hex("081430"),
        "PANEL": _hex("12244d"), "PANEL_HI": _hex("1b3263"), "SUNKEN": _hex("0a1736"),
        "LINE": _hex("2b4884"), "TEXT": _hex("eef4ff"), "MUTED": _hex("9fb3d9"), "DIM": _hex("6f84ad"),
        "ACCENT": _hex("4fa8ff"), "ACCENT2": _hex("8cc8ff"), "ON_ACCENT": _hex("04122e"),
        "WARN": _hex("f5b94a"), "OK": _hex("4cd98a"), "ERR": _hex("ff5d55"),
        "PATTERN": "waves", "PATTERN_COLOR": (255, 255, 255, 80),
    },
    "neon": {
        "label": "Neon",
        "BG_TOP": (20, 14, 38, 255), "BG_BOTTOM": (8, 6, 16, 255),
        "PANEL": (32, 25, 56, 255), "PANEL_HI": (46, 37, 80, 255), "SUNKEN": (14, 10, 28, 255),
        "LINE": (70, 60, 110, 255), "TEXT": (242, 238, 255, 255), "MUTED": (150, 142, 180, 255),
        "DIM": (100, 94, 130, 255),
        "ACCENT": (255, 61, 127, 255), "ACCENT2": (46, 230, 214, 255), "ON_ACCENT": (20, 14, 38, 255),
        "WARN": (255, 196, 61, 255), "OK": (98, 222, 120, 255), "ERR": (255, 90, 90, 255),
        "PATTERN": None, "PATTERN_COLOR": (0, 0, 0, 0),
    },
}
ORDER = ["matrix", "escuro", "ondas", "neon"]
DEFAULT = "matrix"
CURRENT = DEFAULT


def apply(name):
    """Troca o tema (as cores deste módulo são reatribuídas)."""
    global CURRENT
    if name not in THEMES:
        name = DEFAULT
    CURRENT = name
    g = globals()
    for k, v in THEMES[name].items():
        if k != "label":
            g[k] = v


# valores iniciais (substituídos por apply)
BG_TOP = BG_BOTTOM = PANEL = PANEL_HI = SUNKEN = LINE = None
TEXT = MUTED = DIM = ACCENT = ACCENT2 = ON_ACCENT = WARN = OK = ERR = None
PATTERN = PATTERN_COLOR = None
SHADOW = (0, 0, 0, 120)
apply(DEFAULT)

FONT_BODY = "ChakraPetch-Regular.ttf"
FONT_SEMI = "ChakraPetch-SemiBold.ttf"
FONT_BOLD = "ChakraPetch-Bold.ttf"
FONT_PIXEL = "PressStart2P-Regular.ttf"

# Layout
TOPBAR_H = 64
TABBAR_Y = 64
TABBAR_H = 52
CONTENT_Y = 124
FOOTER_H = 48
CONTENT_H = H - CONTENT_Y - FOOTER_H - 8
MARGIN = 32
RADIUS = 14
