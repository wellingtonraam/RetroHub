"""Assistente de mapeamento do controle e tela de teste de entrada.

O assistente lê eventos brutos do joystick (botão, hat ou eixo), então funciona
mesmo quando o SDL não conhece o controle (caso do "GO-Super Gamepad").
"""
from ...i18n import _
import time

from . import Screen
from .. import theme as T
from .. import widgets as W

STEPS = [
    ("up", "CIMA no direcional"), ("down", "BAIXO no direcional"),
    ("left", "ESQUERDA no direcional"), ("right", "DIREITA no direcional"),
    ("a", "o botão A"), ("b", "o botão B"), ("x", "o botão X"), ("y", "o botão Y"),
    ("l1", "o botão L1"), ("r1", "o botão R1"),
    ("select", "o botão SELECT"), ("start", "o botão START"),
]
OPTIONAL = [("stick_up", "o analógico esquerdo para CIMA"),
            ("stick_right", "o analógico esquerdo para a DIREITA"),
            ("l2", "o botão L2"), ("r2", "o botão R2")]
AXIS_CAPTURE = 0.7 * 32767
AXIS_NEUTRAL = 0.3 * 32767


class ControllerWizard(Screen):
    def __init__(self, app, device, first_run=False):
        Screen.__init__(self, app)
        self.dev = device
        self.first_run = first_run
        self.steps = STEPS + OPTIONAL
        self.idx = 0
        self.entries = []
        self.used = set()
        self.axis_prev = {}
        self.message = ""
        self.msg_until = 0
        self.flash_until = 0
        self.wait_release = None

    def on_enter(self):
        self.app.input.raw_listener = self._raw
        self.app.input.release_all()

    def on_exit(self):
        self.app.input.raw_listener = None
        self.app.input.release_all()

    def _say(self, msg):
        self.message = msg
        self.msg_until = time.monotonic() + 1.6

    def _raw(self, dev, kind, index, value):
        if dev is not self.dev or self.idx >= len(self.steps):
            return True
        optional = self.idx >= len(STEPS)
        step = self.steps[self.idx][0]

        if kind == "button":
            if self.wait_release == ("button", index):
                if not value:
                    self.wait_release = None
                return True
            if not value:
                return True
            sig = ("button", index)
            # Nas etapas opcionais, START pula.
            if optional and self._is_start(sig):
                self.wait_release = sig
                self._next(skip=True)
                return True
            entry = {"type": "button", "index": index}
        elif kind == "hat":
            if value == 0:
                self.wait_release = None if self.wait_release and self.wait_release[0] == "hat" else self.wait_release
                return True
            if self.wait_release and self.wait_release[0] == "hat":
                return True
            # usa o primeiro bit ligado
            bit = 1
            while bit <= 8 and not (value & bit):
                bit <<= 1
            sig = ("hat", index, bit)
            entry = {"type": "hat", "index": index, "value": bit}
        else:  # axis
            prev = self.axis_prev.get(index)
            self.axis_prev[index] = value
            if self.wait_release == ("axis", index):
                if abs(value) < AXIS_NEUTRAL:
                    self.wait_release = None
                return True
            # só captura transição de neutro para extremo (evita eixos parados em -32768)
            if prev is None or abs(prev) >= AXIS_NEUTRAL or abs(value) < AXIS_CAPTURE:
                return True
            sign = 1 if value > 0 else -1
            sig = ("axis", index, sign)
            entry = {"type": "axis", "index": index, "sign": sign}

        if sig in self.used:
            self._say(_("Esse botão já foi usado. Pressione outro."))
            self.app.request_redraw()
            return True
        self.wait_release = sig[:2]
        if kind == "hat":
            self.wait_release = ("hat",)
        self._assign(step, entry, sig)
        return True

    def _is_start(self, sig):
        for e in self.entries:
            if e.get("action") == "start" and e["type"] == sig[0] and e["index"] == sig[1]:
                return True
        return False

    def _assign(self, step, entry, sig):
        self.used.add(sig)
        if step in ("stick_up", "stick_right"):
            if entry["type"] != "axis":
                self._say(_("Use o analógico (ou START para pular)."))
                self.used.discard(sig)
                self.app.request_redraw()
                return
            neg, pos = ("down", "up") if step == "stick_up" else ("left", "right")
            self.entries.append({"type": "axis", "index": entry["index"], "sign": entry["sign"], "action": pos})
            self.entries.append({"type": "axis", "index": entry["index"], "sign": -entry["sign"], "action": neg})
            self.used.add(("axis", entry["index"], -entry["sign"]))
        else:
            entry["action"] = step
            self.entries.append(entry)
        self.flash_until = time.monotonic() + 0.25
        self._next()

    def _next(self, skip=False):
        self.idx += 1
        if skip:
            self._say(_("Pulado."))
        if self.idx >= len(self.steps):
            self.app.input.set_raw_map(self.dev, self.entries)
            self.app.pop()
            self.app.toast(_("Controle configurado!"))
        self.app.request_redraw()

    def on_action(self, action):
        # Só chega aqui via teclado (o joystick é capturado em _raw).
        if action in ("b", "select"):
            self.app.pop()
            return True
        return False

    def update(self, dt):
        now = time.monotonic()
        return now < self.msg_until or now < self.flash_until

    def draw(self, g):
        g.backdrop()
        g.text(_("CONFIGURAR CONTROLE"), T.W // 2, 70, T.FONT_PIXEL, 22, T.ACCENT, align="center")
        g.text(self.dev.name, T.W // 2, 112, T.FONT_SEMI, 20, T.MUTED, align="center")
        total = len(self.steps)
        idx = min(self.idx, total - 1)
        __, label = self.steps[idx]
        optional = idx >= len(STEPS)
        flash = time.monotonic() < self.flash_until
        bx, by, bw, bh = 152, 190, 720, 300
        g.rrect(bx, by, bw, bh, 22, T.PANEL_HI if flash else T.PANEL)
        g.text(_("Pressione"), T.W // 2, by + 60, T.FONT_BODY, 26, T.MUTED, align="center")
        g.text(label.upper(), T.W // 2, by + 110, T.FONT_BOLD, 34, T.TEXT, align="center", max_w=bw - 60)
        if optional:
            g.text(_("Opcional: pressione START para pular"), T.W // 2, by + 190, T.FONT_SEMI, 20,
                   T.ACCENT2, align="center")
        # progresso
        px, py, pw = 152, 530, 720
        g.rrect(px, py, pw, 12, 6, T.PANEL)
        g.rrect(px, py, max(12, int(pw * self.idx / float(total))), 12, 6, T.ACCENT)
        g.text(_("%d de %d") % (min(self.idx + 1, total), total), T.W // 2, py + 28, T.FONT_SEMI, 18,
               T.MUTED, align="center")
        if time.monotonic() < self.msg_until:
            g.text(self.message, T.W // 2, 620, T.FONT_SEMI, 22, T.WARN, align="center")
        if self.first_run:
            g.text(_("Primeira execução: o RetroHub precisa saber onde fica cada botão."),
                   T.W // 2, 660, T.FONT_BODY, 18, T.DIM, align="center")

    def hints(self):
        return [("ESC", _("Cancelar (teclado)"))]


class InputTest(Screen):
    """Mostra eventos brutos e ações resolvidas, para diagnóstico."""

    def __init__(self, app):
        Screen.__init__(self, app)
        self.lines = []
        self.actions = []

    def on_enter(self):
        self.app.input.raw_listener = self._raw

    def on_exit(self):
        self.app.input.raw_listener = None

    def _raw(self, dev, kind, index, value):
        self.lines.append("%s  %s %d = %d" % (dev.name[:24], kind, index, value))
        self.lines = self.lines[-12:]
        self.app.request_redraw()
        return False  # deixa o evento seguir para virar ação

    def on_action(self, action):
        self.actions.append(action.upper())
        self.actions = self.actions[-10:]
        if action == "b" and len(self.actions) >= 2 and self.actions[-2] == "B":
            self.app.pop()
        return True

    def draw(self, g):
        g.backdrop()
        g.text(_("TESTE DE CONTROLE"), T.MARGIN, 36, T.FONT_PIXEL, 20, T.ACCENT)
        g.text(_("Pressione B duas vezes seguidas para sair."), T.MARGIN, 76, T.FONT_BODY, 20, T.MUTED)
        W.panel(g, T.MARGIN, 120, 560, 560)
        g.text(_("Eventos brutos"), T.MARGIN + 24, 140, T.FONT_SEMI, 20, T.ACCENT2)
        y = 180
        for line in self.lines:
            g.text(line, T.MARGIN + 24, y, T.FONT_BODY, 19, T.TEXT)
            y += 38
        W.panel(g, 616, 120, T.W - 616 - T.MARGIN, 560)
        g.text(_("Ações"), 640, 140, T.FONT_SEMI, 20, T.ACCENT2)
        y = 180
        for a in self.actions:
            g.text(a, 640, y, T.FONT_BOLD, 24, T.TEXT)
            y += 46
        held = [a.upper() for a in ("up", "down", "left", "right", "a", "b", "x", "y",
                                     "l1", "r1", "select", "start") if self.app.input.is_held(a)]
        g.text("Pressionados: " + (" ".join(held) or "—"), T.MARGIN, 700, T.FONT_SEMI, 20, T.MUTED)

    def hints(self):
        return [("B", _("2x Sair"))]
