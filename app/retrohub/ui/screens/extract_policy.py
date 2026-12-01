"""Política de extração por plataforma: perguntar, sempre extrair ou sempre manter compactado.

A recomendação vem do formato: o es_systems.cfg diz se o sistema (e o
emulador configurado nele) abre .zip/.7z direto.
"""
from ...i18n import _
from . import Screen
from .dialog import ActionMenu
from .. import theme as T
from .. import widgets as W
from ...platforms import BY_ID, PLATFORMS

POLICY_LABEL = {"ask": "Perguntar", "extract": "Sempre extrair", "keep": "Sempre manter compactado"}


def get_policy(app, pid):
    if pid == "arcade":
        return "keep"
    return (app.config.get("extract_policy") or {}).get(pid, "ask")


def set_policy(app, pid, policy):
    pol = dict(app.config.get("extract_policy") or {})
    if policy == "ask":
        pol.pop(pid, None)
    else:
        pol[pid] = policy
    app.config.set("extract_policy", pol)


def recommendation(pf, kind):
    ext = "." + kind
    if pf is None:
        return _("Plataforma desconhecida.")
    if ext in pf.extensions:
        return (_("Esta plataforma abre %s direto no EmulationStation: manter compactado economiza espaço. "
                "Extraia se o núcleo que você usa não abrir compactados.") % ext)
    return _("Esta plataforma não abre %s: é preciso extrair.") % ext


def ask_extract(app, pid, kind, on_choice, title=None):
    """Mostra a pergunta. on_choice(extract: bool) é chamado depois da escolha."""
    pf = app.platforms.get(pid)
    p = BY_ID.get(pid)
    name = p.name if p else _("esta plataforma")
    accepts = pf is not None and ("." + kind) in pf.extensions

    def choose(extract, remember):
        if remember:
            set_policy(app, pid, "extract" if extract else "keep")
            app.toast("%s: %s" % (name, POLICY_LABEL["extract" if extract else "keep"].lower()))
        on_choice(extract)

    opts = [(_("Extrair"), lambda: choose(True, False))]
    if accepts:
        opts.append((_("Manter compactado (.%s)") % kind, lambda: choose(False, False)))
    opts.append((_("Sempre extrair para %s") % name, lambda: choose(True, True)))
    if accepts:
        opts.append((_("Sempre manter compactado para %s") % name, lambda: choose(False, True)))
    info = [(_("Arquivo"), _("compactado .%s") % kind),
            (_("Plataforma"), _("%s · aceita %s") % (name, " ".join(e for e in (pf.extensions if pf else [])
                                                               if e in (".zip", ".7z")) or _("nenhum compactado"))),
            (_("Sugestão"), recommendation(pf, kind))]
    app.push(ActionMenu(app, title or _("Como instalar?"), opts, info=info))


class ExtractPolicyScreen(Screen):
    ROW_H = 48

    def __init__(self, app):
        Screen.__init__(self, app)
        self.sel = 0
        self.rows = [p for p in PLATFORMS]

    def _options(self, pid):
        pf = self.app.platforms.get(pid)
        opts = ["ask", "extract"]
        if pf and any(e in pf.extensions for e in (".zip", ".7z")):
            opts.append("keep")
        return opts

    def on_action(self, action):
        n = len(self.rows)
        if action == "b":
            self.app.pop()
        elif action == "up":
            self.sel = (self.sel - 1) % n
        elif action == "down":
            self.sel = (self.sel + 1) % n
        elif action in ("a", "right", "left"):
            pid = self.rows[self.sel].id
            if pid == "arcade":
                self.app.toast(_("Arcade fica sempre compactado (o romset precisa do .zip)."))
                return True
            opts = self._options(pid)
            cur = get_policy(self.app, pid)
            i = opts.index(cur) if cur in opts else 0
            i = (i + (-1 if action == "left" else 1)) % len(opts)
            set_policy(self.app, pid, opts[i])
        else:
            return False
        return True

    def draw(self, g):
        g.backdrop()
        g.text(_("ARQUIVOS COMPACTADOS"), T.MARGIN, 30, T.FONT_PIXEL, 20, T.ACCENT)
        g.text(_("O que fazer com .zip/.7z baixados, por plataforma. A sugestão vem do que o seu "
               "EmulationStation aceita."), T.MARGIN, 64, T.FONT_BODY, 17, T.MUTED, max_w=T.W - 2 * T.MARGIN)
        x, y, w = T.MARGIN, 100, T.W - 2 * T.MARGIN
        h = T.H - T.FOOTER_H - y - 12
        W.panel(g, x, y, w, h)
        ry = y + 8
        for i, p in enumerate(self.rows):
            pf = self.app.platforms.get(p.id)
            sel = i == self.sel
            if sel:
                g.rrect(x + 8, ry, w - 16, self.ROW_H - 4, 10, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, self.ROW_H - 4, 2, T.ACCENT)
            cy = ry + (self.ROW_H - 4) // 2
            g.text(p.name, x + 28, cy, T.FONT_SEMI, 19, T.TEXT, valign="middle", max_w=260)
            acc = [e for e in (pf.extensions if pf else []) if e in (".zip", ".7z")]
            g.text(_("abre %s") % " ".join(acc) if acc else _("não abre compactados"), x + 300, cy, T.FONT_BODY, 16,
                   T.MUTED, valign="middle")
            pol = get_policy(self.app, p.id)
            label = _("Sempre compactado (romset)") if p.id == "arcade" else POLICY_LABEL[pol]
            color = T.ACCENT2 if pol != "ask" else T.TEXT
            g.text(label, x + w - 28, cy, T.FONT_SEMI, 17, color, align="right", valign="middle")
            ry += self.ROW_H

    def hints(self):
        return [("A", _("Mudar")), ("B", _("Voltar"))]
