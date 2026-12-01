"""Aba Downloads: fila com progresso, velocidade, tempo restante e ações."""
from ...i18n import _
import json
import os

from . import Panel
from .dialog import ActionMenu, ConfirmDialog
from .. import cards
from .. import theme as T
from .. import widgets as W
from ... import titles

STATUS = {
    "queued": ("Na fila", T.MUTED),
    "downloading": ("Baixando", T.ACCENT2),
    "verifying": ("Conferindo", T.ACCENT2),
    "paused": ("Pausado", T.WARN),
    "completed": ("Baixado", T.OK),
    "failed": ("Falhou", T.ERR),
    "canceled": ("Cancelado", T.DIM),
    "install_pending": ("Aguardando instalação", T.MUTED),
    "installing": ("Instalando", T.ACCENT2),
    "installed": ("Instalado", T.OK),
    "conflict": ("Conflito", T.WARN),
    "install_failed": ("Falha ao instalar", T.ERR),
    "uninstalled": ("Desinstalado", T.DIM),
    "awaiting_choice": ("Escolha: extrair?", T.WARN),
}


def fmt_time(s):
    if s is None:
        return None
    s = int(s)
    if s < 60:
        return "%d s" % s
    if s < 3600:
        return "%d min %02d s" % (s // 60, s % 60)
    return "%d h %02d min" % (s // 3600, (s % 3600) // 60)


def status_line(row, lv):
    """Texto de progresso de um download."""
    st = row["status"]
    total = (lv.total if lv else None) or row["total"]
    got = lv.received if lv else row["received"]
    size = titles.human_size(total)
    if st in ("downloading", "verifying") and lv and lv.phase:
        return "%s %d%%" % (lv.phase, int((lv.phase_frac or 0) * 100))
    if st == "downloading":
        bits = []
        if total:
            bits.append(_("%s de %s") % (titles.human_size(got) or "0 B", size))
        elif got:
            bits.append(titles.human_size(got))
        if lv and lv.speed > 0:
            bits.append("%s/s" % titles.human_size(int(lv.speed)))
        eta = fmt_time(lv.eta) if lv else None
        if eta:
            bits.append(_("faltam %s") % eta)
        return "  ·  ".join(bits) or _("Conectando…")
    if st == "verifying":
        return _("Conferindo checksum…")
    if st == "queued":
        return _("Aguardando a vez") + ((" · %s" % size) if size else "")
    if st == "paused":
        pct = (" · %d%%" % (100 * got // total)) if total else ""
        return _("Pausado em %s%s") % (titles.human_size(got) or "0 B", pct)
    chk = _("checksum conferido") if row["verified"] == 1 else _("sem checksum na fonte")
    if st == "completed":
        return "%s · %s · pressione A para instalar" % (size or "", chk)
    if st in ("install_pending", "installing"):
        return _("Extraindo e copiando para %s…") % (row["dest_dir"] or _("a pasta da plataforma"))
    if st == "installed":
        paths = json.loads(row["installed_paths"] or "[]")
        where = os.path.relpath(paths[0], os.path.dirname(row["dest_dir"])) if paths and row["dest_dir"] else ""
        extra_n = (_(" (+%d arquivos)") % (len(paths) - 1)) if len(paths) > 1 else ""
        return "%s%s · %s" % (where.replace("\\", "/"), extra_n, chk)
    if st == "awaiting_choice":
        return "%s · baixado · pressione A para escolher extrair ou manter compactado" % (size or "")
    if st == "uninstalled":
        return _("Arquivos instalados foram apagados")
    if st in ("failed", "conflict", "install_failed"):
        return row["error"] or _("Erro desconhecido")
    return ""


class DownloadsPanel(Panel):
    ROW_H = 96

    def __init__(self, screen):
        Panel.__init__(self, screen)
        self.rows = []
        self.sel = 0
        self.scroll = 0
        self._acc = 0.0

    def refresh(self):
        self.rows = self.app.downloads.rows()
        self.sel = min(self.sel, max(0, len(self.rows) - 1))

    def on_show(self):
        self.refresh()

    def update(self, dt):
        self._acc += dt
        busy = any(r["status"] in ("queued", "downloading", "verifying", "install_pending", "installing")
                   for r in self.rows)
        if self._acc >= (0.5 if busy else 2.0):
            self._acc = 0.0
            before = [(r["id"], r["status"]) for r in self.rows]
            self.refresh()
            return busy or before != [(r["id"], r["status"]) for r in self.rows]
        return busy

    def on_action(self, action):
        n = len(self.rows)
        if action == "up" and n:
            self.sel = (self.sel - 1) % n
        elif action == "down" and n:
            self.sel = (self.sel + 1) % n
        elif action == "a" and n:
            self._menu(self.rows[self.sel])
        elif action == "x":
            k = self.app.downloads.clear_finished()
            self.refresh()
            self.app.toast(_("%d item(ns) removido(s) da lista") % k if k else _("Nada para limpar"))
        else:
            return False
        return True

    def _menu(self, row):
        did = row["id"]
        dm = self.app.downloads
        st = row["status"]
        info = [(_("Fonte"), row["source_name"] or "—"), (_("Arquivo"), row["filename"] or "—"),
                (_("Endereço"), row["url"] or json.loads(row["uris"])[0])]
        paths = json.loads(row.get("installed_paths") or "[]")
        if paths:
            info.append((_("Instalado em"), paths[0] + (" (+%d)" % (len(paths) - 1) if len(paths) > 1 else "")))
        elif row["final_path"]:
            info.append((_("Baixado em"), row["final_path"]))
        else:
            info.append((_("Pasta temporária"), row["staging_dir"]))
        if row.get("install_note"):
            info.append((_("Observação"), row["install_note"]))
        info.append((_("Destino"), row["dest_dir"] or "—"))
        if row["got_sha1"]:
            info.append(("SHA1", row["got_sha1"]))
        if row["error"]:
            info.append((_("Erro"), row["error"]))

        def act(fn, msg):
            def run():
                fn(did)
                self.refresh()
                self.app.toast(msg)
            return run
        opts = []
        if st in ("downloading", "queued", "verifying"):
            opts.append((_("Pausar"), act(dm.pause, _("Download pausado"))))
            opts.append((_("Cancelar download"), lambda: self._confirm_cancel(row)))
        elif st == "paused":
            opts.append((_("Retomar"), act(dm.resume, _("Download retomado"))))
            opts.append((_("Cancelar download"), lambda: self._confirm_cancel(row)))
        elif st in ("failed", "canceled"):
            opts.append((_("Tentar de novo"), act(dm.retry, _("Download na fila de novo"))))
            opts.append((_("Remover da lista"), act(dm.remove, _("Removido da lista"))))
        elif st == "awaiting_choice":
            self._choose(row)
            return
        elif st == "completed":
            opts.append((_("Instalar agora"), lambda: self._install(did)))
            opts.append((_("Apagar arquivo baixado"), lambda: self._discard(row)))
        elif st == "conflict":
            opts.append((_("Instalar com outro nome (sem apagar o existente)"), lambda: self._install(did, True)))
            opts.append((_("Apagar arquivo baixado"), lambda: self._discard(row)))
        elif st == "install_failed":
            opts.append((_("Tentar instalar de novo"), lambda: self._install(did)))
            opts.append((_("Apagar arquivo baixado"), lambda: self._discard(row)))
        elif st == "installed":
            opts.append((_("Desinstalar (apaga os arquivos instalados)"), lambda: self._confirm_uninstall(row)))
            opts.append((_("Remover da lista (o jogo continua instalado)"), act(dm.remove, _("Removido da lista"))))
        elif st == "uninstalled":
            opts.append((_("Remover da lista"), act(dm.remove, _("Removido da lista"))))
        self.app.push(ActionMenu(self.app, row["title"], opts, info=info))

    def _choose(self, row):
        from .extract_policy import ask_extract
        extra = json.loads(row["extra"] or "{}")
        kind = (extra.get("archive") or {}).get("kind", "zip")
        ask_extract(self.app, row["platform"], kind, lambda extract: self._install(row["id"], extract=extract),
                    title=_("Instalar \u201c%s\u201d") % row["title"])

    def _install(self, did, rename=False, extract=None):
        try:
            self.app.downloads.request_install(did, rename=rename, extract=extract)
            self.app.toast(_("Instalando…"))
        except ValueError as e:
            self.app.toast(str(e), seconds=3.5)
        self.refresh()

    def _discard(self, row):
        def do():
            self.app.downloads.discard_file(row["id"])
            self.refresh()
            self.app.toast(_("Arquivo baixado apagado"))
        self.app.push(ConfirmDialog(self.app, _("Apagar arquivo baixado?"),
                                    _("O arquivo de \u201c%s\u201d será apagado da pasta de downloads. "
                                    "Nada instalado é afetado.") % row["title"], do, yes=_("Apagar"), danger=True))

    def _confirm_uninstall(self, row):
        paths = json.loads(row.get("installed_paths") or "[]")

        def do():
            n = self.app.downloads.uninstall(row["id"])
            self.refresh()
            self.app.toast("%d arquivo(s) apagado(s)" % n)
        self.app.push(ConfirmDialog(self.app, _("Desinstalar?"),
                                    _("Apaga só o que o RetroHub instalou: %d arquivo(s) de \u201c%s\u201d. "
                                    "Saves e outros arquivos não são tocados.") % (len(paths), row["title"]),
                                    do, yes=_("Desinstalar"), danger=True))

    def _confirm_cancel(self, row):
        def do():
            self.app.downloads.cancel(row["id"])
            self.refresh()
            self.app.toast(_("Download cancelado"))
        self.app.push(ConfirmDialog(self.app, _("Cancelar download?"),
                                    _("A parte já baixada de “%s” será apagada.") % row["title"],
                                    do, yes=_("Cancelar download"), no=_("Voltar"), danger=True))

    def draw(self, g, x, y, w, h):
        W.panel(g, x, y, w, h)
        if not self.rows:
            W.empty_state(g, x, y, w, h, _("Nenhum download"), _("Abra um jogo em Explorar ou Pesquisa e pressione "
                          "A em uma opção de download."))
            return
        visible = max(1, (h - 16) // self.ROW_H)
        if self.sel < self.scroll:
            self.scroll = self.sel
        elif self.sel >= self.scroll + visible:
            self.scroll = self.sel - visible + 1
        ry = y + 8
        for i in range(self.scroll, min(len(self.rows), self.scroll + visible)):
            row = self.rows[i]
            lv = self.app.downloads.live.get(row["id"])
            sel = i == self.sel
            rh = self.ROW_H - 8
            if sel:
                g.rrect(x + 8, ry, w - 16, rh, 12, T.PANEL_HI)
                g.rrect(x + 8, ry, 5, rh, 2, T.ACCENT)
            # miniatura
            extra = json.loads(row["extra"] or "{}")
            g.rrect(x + 24, ry + 8, 72, rh - 16, 8, T.SUNKEN)
            im = self.app.images.get(extra.get("cover")) if extra.get("cover") else None
            if im is not None:
                g.push_clip(x + 24, ry + 8, 72, rh - 16)
                g.image(im, x + 24, ry + 8, 72, rh - 16, fit="contain")
                g.pop_clip()
            tx = x + 112
            label, color = STATUS.get(row["status"], (row["status"], T.MUTED))
            right = x + w - 28
            lw, __ = g.measure(label, T.FONT_SEMI, 15)
            g.rrect(right - lw - 22, ry + 10, lw + 22, 26, 13, (color[0], color[1], color[2], 50))
            g.text(label, right - 11, ry + 23, T.FONT_SEMI, 15, color, align="right", valign="middle")
            g.text(row["title"], tx, ry + 8, T.FONT_SEMI, 21, T.TEXT, max_w=right - lw - 40 - tx)
            tw = cards.platform_tag(g, tx, ry + 38, row["platform"], h=20)
            g.text(row["source_name"] or "", tx + tw + 8, ry + 48, T.FONT_BODY, 15, T.MUTED, valign="middle",
                   max_w=260)
            line = status_line(row, lv)
            g.text(line, tx, ry + 62, T.FONT_BODY, 15, T.ERR if row["status"] == "failed" else T.MUTED,
                   max_w=right - tx)
            # barra de progresso
            total = (lv.total if lv else None) or row["total"]
            got = lv.received if lv else row["received"]
            if row["status"] in ("downloading", "paused", "queued", "verifying") and total:
                frac = min(1.0, got / float(total))
                bx, bw = x + w - 300, 272
                g.rrect(bx, ry + 46, bw, 8, 4, T.PANEL)
                g.rrect(bx, ry + 46, max(8, int(bw * frac)), 8, 4,
                        T.WARN if row["status"] == "paused" else T.ACCENT2)
            ry += self.ROW_H

    def hints(self):
        return [("A", _("Opções")), ("X", _("Limpar concluídos"))]
