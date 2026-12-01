"""Aba Fontes: lista, adicionar, remover, ativar/desativar e sincronizar."""
from ...i18n import _, plural
import time
import urllib.parse

from . import Panel
from .dialog import ActionMenu, ConfirmDialog
from .folder_browser import FolderBrowser
from .osk import OnScreenKeyboard
from .. import theme as T
from .. import widgets as W

STATUS = {
    "pending": ("Aguardando", T.MUTED),
    "syncing": ("Sincronizando", T.ACCENT2),
    "ok": ("Atualizada", T.OK),
    "error": ("Erro", T.ERR),
    "offline": ("Offline", T.WARN),
}
KIND_LABEL = {"json": "JSON (Hydra/RetroHub)", "homebrewhub": "Homebrew Hub (API)", "smb": "Samba (rede local)"}


def ago(ts):
    if not ts:
        return _("nunca")
    d = time.time() - ts
    if d < 60:
        return _("agora")
    if d < 3600:
        return _("há %d min") % (d // 60)
    if d < 86400:
        return _("há %d h") % (d // 3600)
    return _("há %d dias") % (d // 86400)


class SourcesPanel(Panel):
    ROW_H = 92

    def __init__(self, screen):
        Panel.__init__(self, screen)
        self.sel = 0
        self.scroll = 0
        self.rows = []
        self.refresh()

    def refresh(self):
        self.rows = self.app.store.sources()
        self.sel = min(self.sel, max(0, len(self.rows) - 1))

    def on_show(self):
        self.refresh()

    def update(self, dt):
        # enquanto houver sincronização, relê a lista ~3x por segundo para mostrar o progresso
        busy = self.app.sources.progress.active() or any(r["status"] in ("syncing", "pending") for r in self.rows)
        if not busy:
            return False
        self._acc = getattr(self, "_acc", 0.0) + dt
        if self._acc >= 0.33:
            self._acc = 0.0
            self.refresh()
            return True
        return False

    # ------------------------------------------------------------ ações
    def on_action(self, action):
        n = len(self.rows)
        if action == "up" and n:
            self.sel = (self.sel - 1) % n
        elif action == "down" and n:
            self.sel = (self.sel + 1) % n
        elif action == "x":
            self._add_menu()
        elif action == "y":
            self.app.sync_sources()
            self.app.toast(_("Sincronizando todas as fontes ativas"))
            self.refresh()
        elif action == "a" and n:
            self._menu(self.rows[self.sel])
        else:
            return False
        return True

    def _menu(self, src):
        sid = src["id"]
        info = [(_("Endereço"), src["url"]), (_("Tipo"), KIND_LABEL.get(src["kind"], src["kind"])),
                (_("Situação"), self._status(src)[0]), (_("Jogos"), str(src["item_count"])),
                (_("Sincronizada"), ago(src["synced_at"]))]
        if src["skipped_count"]:
            info.append((_("Ignorados"), _("%d itens sem arquivo válido ou não permitidos") % src["skipped_count"]))
        if src["error"]:
            info.append((_("Erro"), src["error"]))
        opts = []
        if src["status"] == "syncing":
            opts.append((_("Cancelar sincronização"), lambda: self.app.sources.cancel(sid)))
        else:
            opts.append((_("Sincronizar agora"), lambda: self._sync(sid)))
        if src["enabled"]:
            opts.append((_("Desativar"), lambda: self._enable(sid, False)))
        else:
            opts.append((_("Ativar"), lambda: self._enable(sid, True)))
        opts.append((_("Remover fonte"), lambda: self._confirm_remove(src)))
        self.app.push(ActionMenu(self.app, src["name"] or _("Fonte"), opts, info=info))

    def _sync(self, sid):
        self.app.sync_sources([sid])
        self.refresh()

    def _enable(self, sid, on):
        self.app.sources.set_enabled(sid, on)
        self.app.data_changed()
        self.refresh()
        self.app.toast(_("Fonte ativada") if on else _("Fonte desativada"))

    def _confirm_remove(self, src):
        def do():
            self.app.sources.remove(src["id"])
            self.app.data_changed()
            self.refresh()
            self.app.toast(_("Fonte removida"))
        self.app.push(ConfirmDialog(self.app, _("Remover fonte?"),
                                    _("“%s” e os %d jogos dela sairão da pesquisa. Nenhum jogo instalado é apagado.")
                                    % (src["name"] or src["url"], src["item_count"]), do, yes=_("Remover"), danger=True))

    def _add_menu(self):
        opts = [
            (_("Servidor Samba (rede local)"), self._add_smb),
            (_("Digitar URL de uma fonte JSON"), self._add_url),
            (_("Escolher arquivo .json no cartão"), self._add_file),
            (_("Restaurar fontes padrão"), self._restore),
        ]
        self.app.push(ActionMenu(self.app, _("Adicionar fonte"), opts, info=[
            (_("Formato"), _("JSON no padrão do Hydra (name + downloads)")),
            (_("Aviso"), _("Adicione apenas fontes de conteúdo que você pode baixar legalmente.")),
        ]))

    def _add_smb(self):
        from .smb_screens import SmbServersScreen
        self.app.push(SmbServersScreen(self.app, on_source_added=self._smb_added))

    def _smb_added(self, sid):
        self.refresh()
        self.sel = max(0, len(self.rows) - 1)

    def _add_url(self):
        self.app.push(OnScreenKeyboard(self.app, _("URL da fonte (.json)"), self._added, initial="https://",
                                       max_len=300, layout="url"))

    def _add_file(self):
        roots = self.app.env.rom_roots
        start = roots[0] if roots else None
        self.app.push(FolderBrowser(self.app, _("Escolher fonte .json"), start, self._added, file_exts=(".json",)))

    def _added(self, value):
        if not value or value == "https://":
            return
        try:
            sid = self.app.sources.add(value)
        except ValueError as e:
            self.app.toast(str(e), seconds=3.5)
            return
        self.refresh()
        self.sel = len(self.rows) - 1
        self.app.sync_sources([sid])
        self.app.toast(_("Fonte adicionada. Sincronizando…"))

    def _restore(self):
        n = self.app.sources.restore_defaults()
        self.refresh()
        if n:
            self.app.sync_sources()
        self.app.toast(_("%d fonte(s) padrão restaurada(s)") % n if n else _("As fontes padrão já estão na lista"))

    # ------------------------------------------------------------ desenho
    def _status(self, src):
        if not src["enabled"]:
            return _("Desativada"), T.DIM
        return STATUS.get(src["status"], (src["status"], T.MUTED))

    def draw(self, g, x, y, w, h):
        W.panel(g, x, y, w, h)
        if not self.rows:
            W.empty_state(g, x, y, w, h, _("Nenhuma fonte"), _("Pressione X para adicionar uma fonte por URL ou "
                          "arquivo .json, ou restaurar as fontes padrão."))
            return
        visible = max(1, (h - 16) // self.ROW_H)
        if self.sel < self.scroll:
            self.scroll = self.sel
        elif self.sel >= self.scroll + visible:
            self.scroll = self.sel - visible + 1
        ry = y + 8
        for i in range(self.scroll, min(len(self.rows), self.scroll + visible)):
            src = self.rows[i]
            sel = i == self.sel
            rh = self.ROW_H - 8
            if sel:
                g.rrect(x + 8, ry, w - 16, rh, 12, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, rh, 2, T.ACCENT)
            enabled = bool(src["enabled"])
            g.text(src["name"] or _("Fonte sem nome"), x + 32, ry + 14, T.FONT_BOLD, 22,
                   T.TEXT if enabled else T.MUTED, max_w=w - 340)
            shown = urllib.parse.unquote(src["url"]) if src["url"].startswith("smb://") else src["url"]
            g.text(shown, x + 32, ry + 48, T.FONT_BODY, 16, T.DIM, max_w=w - 340, cut="start")
            label, color = self._status(src)
            right = x + w - 28
            lw, __ = g.measure(label, T.FONT_SEMI, 16)
            g.rrect(right - lw - 24, ry + 12, lw + 24, 28, 14, (color[0], color[1], color[2], 50))
            g.text(label, right - 12, ry + 26, T.FONT_SEMI, 16, color, align="right", valign="middle")
            prog = self.app.sources.progress.get(src["id"])
            if prog:
                text, frac = prog
                g.text(text, right, ry + 50, T.FONT_BODY, 16, T.ACCENT2, align="right", max_w=280)
                if frac is not None:
                    g.rrect(x + 32, ry + rh - 10, w - 80, 5, 2, T.PANEL)
                    g.rrect(x + 32, ry + rh - 10, max(5, int((w - 80) * frac)), 5, 2, T.ACCENT2)
            else:
                n = src["item_count"]
                sub = "%s · %s" % (plural(n, "%d jogo", "%d jogos"), ago(src["synced_at"]))
                g.text(sub, right, ry + 50, T.FONT_BODY, 16, T.MUTED, align="right")
            ry += self.ROW_H

    def hints(self):
        return [("A", _("Opções")), ("X", _("Adicionar")), ("Y", _("Sincronizar"))]
