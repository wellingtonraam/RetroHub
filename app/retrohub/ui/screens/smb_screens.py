"""Telas dos servidores Samba: lista, importar do SMBrowser e formulário."""
from ...i18n import _
from . import Screen
from .dialog import ActionMenu, ConfirmDialog
from .osk import OnScreenKeyboard
from .. import theme as T
from .. import widgets as W
from ... import smb


def _test(app, server, title="Testar conexão"):
    app.toast(_("Testando //%s/%s…") % (server.host, server.share or ""), seconds=10)

    def job():
        return smb.transport_for(server).test()

    def done(res):
        if isinstance(res, Exception):
            app.toast(_("Falhou: %s") % res, seconds=5)
        else:
            app.toast(_("Conexão OK com //%s/%s") % (server.host, server.share))
    app.tasks.submit(job, on_done=done, on_error=done)


class SmbServersScreen(Screen):
    ROW_H = 64

    def __init__(self, app, on_source_added=None):
        Screen.__init__(self, app)
        self.on_source_added = on_source_added
        self.sel = 0
        self.refresh()

    def refresh(self):
        self.servers = self.app.smb.all()
        self.importable = [s for s in smb.import_smbrowser() if s.id not in set(x.id for x in self.servers)]
        self.rows = [("server", s) for s in self.servers] + [("new", None)]
        if self.importable:
            self.rows.append(("import", None))
        self.sel = min(self.sel, len(self.rows) - 1)

    def on_enter(self):
        self.refresh()

    def on_action(self, action):
        n = len(self.rows)
        if action == "b":
            self.app.pop()
        elif action == "up":
            self.sel = (self.sel - 1) % n
        elif action == "down":
            self.sel = (self.sel + 1) % n
        elif action == "a":
            kind, s = self.rows[self.sel]
            if kind == "new":
                self.app.push(SmbServerForm(self.app, None, self._saved))
            elif kind == "import":
                for srv in self.importable:
                    self.app.smb.save(srv)
                self.app.toast(_("%d servidor(es) importado(s) do SMBrowser") % len(self.importable))
                self.refresh()
            else:
                self._menu(s)
        else:
            return False
        return True

    def _saved(self, server):
        self.refresh()

    def _menu(self, s):
        url = s.url()
        exists = self.app.store.source_by_url(url)
        opts = []
        if exists:
            opts.append((_("Já é uma fonte (sincronizar agora)"), lambda: self._sync_existing(exists["id"])))
        else:
            opts.append((_("Usar esta pasta como fonte de jogos"), lambda: self._add_source(s)))
        opts += [(_("Testar conexão"), lambda: _test(self.app, s)),
                 (_("Editar"), lambda: self.app.push(SmbServerForm(self.app, s, self._saved))),
                 (_("Remover servidor"), lambda: self._remove(s))]
        info = [(_("Servidor"), s.host), (_("Pasta"), s.share or "—"),
                (_("Usuário"), s.user or "convidado"), (_("Endereço"), url)]
        self.app.push(ActionMenu(self.app, s.name or s.host, opts, info=info))

    def _add_source(self, s):
        try:
            sid = self.app.sources.add(s.url())
        except ValueError as e:
            self.app.toast(str(e), seconds=4)
            return
        self.app.store.update_source(sid, name=_("Samba: %s") % (s.name or s.host))
        self.app.sync_sources([sid])
        self.app.toast(_("Fonte Samba adicionada. Listando as ROMs…"))
        if self.on_source_added:
            self.on_source_added(sid)
        self.app.pop()

    def _sync_existing(self, sid):
        self.app.sync_sources([sid])
        self.app.toast(_("Sincronizando…"))
        self.app.pop()

    def _remove(self, s):
        def do():
            self.app.smb.remove(s.id)
            self.refresh()
            self.app.toast(_("Servidor removido (as fontes que usam ele continuam na lista)"))
        self.app.push(ConfirmDialog(self.app, _("Remover servidor?"), _("Apaga só o cadastro de %s no RetroHub.")
                                    % (s.name or s.host), do, yes=_("Remover"), danger=True))

    def draw(self, g):
        g.backdrop()
        g.text(_("SERVIDORES SAMBA"), T.MARGIN, 30, T.FONT_PIXEL, 20, T.ACCENT)
        g.text(_("Escolha a pasta de ROMs do seu servidor. As ROMs viram jogos pesquisáveis e o "
               "“Baixar” copia para o console."), T.MARGIN, 64, T.FONT_BODY, 17, T.MUTED,
               max_w=T.W - 2 * T.MARGIN)
        x, y, w = T.MARGIN, 100, T.W - 2 * T.MARGIN
        h = T.H - T.FOOTER_H - y - 12
        W.panel(g, x, y, w, h)
        ry = y + 8
        for i, (kind, s) in enumerate(self.rows):
            sel = i == self.sel
            if sel:
                g.rrect(x + 8, ry, w - 16, self.ROW_H - 6, 12, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, self.ROW_H - 6, 2, T.ACCENT)
            cy = ry + (self.ROW_H - 6) // 2
            if kind == "server":
                g.text(s.name or s.host, x + 30, ry + 8, T.FONT_SEMI, 21, T.TEXT, max_w=w - 360)
                g.text("//%s/%s" % (s.host, s.share), x + 30, ry + 36, T.FONT_BODY, 15, T.MUTED, max_w=w - 360)
                g.text(s.user or "convidado", x + w - 28, cy, T.FONT_BODY, 16, T.MUTED, align="right",
                       valign="middle")
            elif kind == "new":
                g.text(_("+  Novo servidor"), x + 30, cy, T.FONT_SEMI, 21, T.ACCENT2, valign="middle")
            else:
                g.text(_("Importar %d servidor(es) do SMBrowser") % len(self.importable), x + 30, cy, T.FONT_SEMI,
                       21, T.ACCENT2, valign="middle")
            ry += self.ROW_H

    def hints(self):
        return [("A", _("Abrir")), ("B", _("Voltar"))]


class SmbServerForm(Screen):
    ROW_H = 58
    FIELDS = [("name", "Nome", "text"), ("host", "Servidor (IP ou nome)", "url"),
              ("share", "Compartilhamento/pasta (ex.: Jogos/ROMs)", "url"),
              ("user", "Usuário (vazio = convidado)", "text"), ("domain", "Domínio (opcional)", "text"),
              ("password", "Senha", "secret"), ("smb1", "Forçar SMB1 (servidores antigos)", "toggle")]

    def __init__(self, app, server, on_saved):
        Screen.__init__(self, app)
        self.orig_id = server.id if server else None
        self.v = server.to_dict() if server else smb.Server().to_dict()
        self.on_saved = on_saved
        self.sel = 0
        self.rows = [f[0] for f in self.FIELDS] + ["_test", "_save"]

    def _server(self):
        d = dict(self.v)
        d["id"] = ""
        return smb.Server(**d)

    def on_action(self, action):
        n = len(self.rows)
        if action == "b":
            self.app.pop()
        elif action == "up":
            self.sel = (self.sel - 1) % n
        elif action == "down":
            self.sel = (self.sel + 1) % n
        elif action == "a":
            key = self.rows[self.sel]
            if key == "_test":
                if not self.v["host"]:
                    self.app.toast(_("Preencha o servidor primeiro."))
                else:
                    _test(self.app, self._server())
            elif key == "_save":
                self._save()
            else:
                field = [f for f in self.FIELDS if f[0] == key][0]
                if field[2] == "toggle":
                    self.v[key] = not self.v[key]
                else:
                    def done(val, key=key):
                        if val is not None:
                            self.v[key] = val
                    self.app.push(OnScreenKeyboard(self.app, field[1], done, initial=self.v[key] or "",
                                                   max_len=120, layout="url" if field[2] == "url" else "text"))
        else:
            return False
        return True

    def _save(self):
        if not self.v["host"] or not self.v["share"]:
            self.app.toast(_("Preencha servidor e compartilhamento."))
            return
        s = self._server()
        if self.orig_id and self.orig_id != s.id:
            self.app.smb.remove(self.orig_id)
        self.app.smb.save(s)
        self.app.pop()
        self.app.toast(_("Servidor salvo"))
        self.on_saved(s)

    def draw(self, g):
        g.backdrop()
        g.text(_("NOVO SERVIDOR") if not self.orig_id else _("EDITAR SERVIDOR"), T.MARGIN, 30, T.FONT_PIXEL, 20,
               T.ACCENT)
        x, y, w = T.MARGIN, 80, T.W - 2 * T.MARGIN
        h = T.H - T.FOOTER_H - y - 12
        W.panel(g, x, y, w, h)
        ry = y + 8
        for i, key in enumerate(self.rows):
            sel = i == self.sel
            if sel:
                g.rrect(x + 8, ry, w - 16, self.ROW_H - 6, 12, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, self.ROW_H - 6, 2, T.ACCENT)
            cy = ry + (self.ROW_H - 6) // 2
            if key == "_test":
                g.text(_("Testar conexão"), x + 30, cy, T.FONT_SEMI, 20, T.ACCENT2, valign="middle")
            elif key == "_save":
                g.text(_("Salvar"), x + 30, cy, T.FONT_BOLD, 20, T.ACCENT, valign="middle")
            else:
                label, kind = [(f[1], f[2]) for f in self.FIELDS if f[0] == key][0]
                g.text(label, x + 30, cy, T.FONT_SEMI, 18, T.MUTED, valign="middle")
                val = self.v[key]
                if kind == "toggle":
                    shown = "sim" if val else _("não")
                elif kind == "secret":
                    shown = "•" * len(val) if val else "—"
                else:
                    shown = val or "—"
                g.text(shown, x + w - 28, cy, T.FONT_SEMI, 19, T.TEXT, align="right", valign="middle",
                       max_w=w // 2 - 40)
            ry += self.ROW_H
        g.text(_("A senha fica salva no cartão, no arquivo de configuração do RetroHub (como no SMBrowser)."),
               x + 24, y + h - 30, T.FONT_BODY, 14, T.DIM, max_w=w - 48)

    def hints(self):
        return [("A", _("Editar")), ("B", _("Cancelar"))]
