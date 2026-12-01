"""Página do jogo: fundo com screenshot, capa, ficha, descrição, galeria e opções."""
from ...i18n import _
from . import Screen
from .. import cards
from .. import theme as T
from .. import widgets as W
from ... import net, titles
from ...catalog import screenshot_urls
from ...platforms import BY_ID

TYPE_LABEL = {"game": "Jogo", "demo": "Demo", "tool": "Ferramenta", "music": "Música"}
BACK_H = 300


class GameScreen(Screen):
    OPT_H = 58

    def __init__(self, app, result):
        Screen.__init__(self, app)
        self.r = result
        self.sel = 0
        self.shot = 0
        self.shots = screenshot_urls(result)
        self.show_desc = False

    def on_enter(self):
        # tamanho real dos arquivos (HEAD) quando a fonte não informa
        for o in self.r.options[:6]:
            if o.file_size or not o.uris or not o.uris[0].startswith("http"):
                continue

            def done(res, o=o):
                if isinstance(res, tuple) and res[0]:
                    o.file_size = res[0]
                    o.size_label = titles.human_size(res[0])
                    o.extra["resumable"] = res[1]
            self.app.tasks.submit(net.head, o.uris[0], on_done=done, on_error=lambda e: None)

    def on_action(self, action):
        n = len(self.r.options)
        if self.show_desc:
            if action in ("b", "y", "a"):
                self.show_desc = False
                return True
            return False
        if action == "b":
            self.app.pop()
        elif action == "up":
            self.sel = (self.sel - 1) % n
        elif action == "down":
            self.sel = (self.sel + 1) % n
        elif action in ("left", "l1") and self.shots:
            self.shot = (self.shot - 1) % len(self.shots)
        elif action in ("right", "r1") and self.shots:
            self.shot = (self.shot + 1) % len(self.shots)
        elif action == "y":
            self.show_desc = True
        elif action == "select_tap":
            from .image_viewer import ImageViewer
            from ...catalog import gallery_urls
            gallery = gallery_urls(self.r)
            start = 0
            if self.shots:
                cur = self.shots[self.shot]
                start = gallery.index(cur) if cur in gallery else 0
            self.app.push(ImageViewer(self.app, gallery, start, self.r.title))
        elif action == "a":
            self._download(self.r.options[self.sel])
        else:
            return False
        return True

    def _download(self, o):
        from ... import installer
        from .extract_policy import ask_extract
        kind = installer.kind_from_name(o.extra.get("filename") or (o.uris[0] if o.uris else ""))
        pid = self.r.platform
        if kind and kind != "rar" and pid != "arcade" and self.app.extract_policy(pid) == "ask":
            ask_extract(self.app, pid, kind, lambda extract: self._enqueue(o, extract),
                        title=_("Baixar \u201c%s\u201d") % self.r.title)
            return
        self._enqueue(o, None)

    def _enqueue(self, o, extract):
        from ..cards import covers_of
        try:
            self.app.downloads.enqueue(o, self.r, cover_urls=covers_of(self.r), extract=extract)
        except ValueError as e:
            self.app.toast(str(e), seconds=3.5)
            return
        self.app.toast(_("Adicionado aos downloads"))

    def _dl_state(self, o):
        row = self.app.downloads.for_item("%s:%s" % (o.source_id, o.ext_id))
        if not row:
            return None
        st = row["status"]
        lv = self.app.downloads.live.get(row["id"])
        if st == "downloading":
            total = (lv.total if lv else None) or row["total"]
            got = lv.received if lv else row["received"]
            return (_("Baixando %d%%") % (100 * got // total)) if total else _("Baixando"), T.ACCENT2
        return {"queued": (_("Na fila"), T.MUTED), "verifying": (_("Conferindo"), T.ACCENT2),
                "paused": (_("Pausado"), T.WARN), "completed": (_("Baixado"), T.OK),
                "failed": (_("Falhou"), T.ERR), "install_pending": (_("Instalando"), T.ACCENT2),
                "installing": (_("Instalando"), T.ACCENT2), "installed": (_("Instalado"), T.OK),
                "conflict": (_("Conflito"), T.WARN), "install_failed": (_("Falha ao instalar"), T.ERR),
                "awaiting_choice": (_("Escolha: extrair?"), T.WARN)}.get(st)

    # ------------------------------------------------------------ desenho
    def _facts(self):
        e, r = self.r.extra, self.r
        facts = []
        if e.get("developer"):
            facts.append((_("Desenvolvedor"), e["developer"]))
        if e.get("year"):
            facts.append((_("Ano"), e["year"]))
        if r.genres:
            facts.append((_("Gênero"), ", ".join(r.genres[:4])))
        if e.get("typetag"):
            facts.append((_("Tipo"), TYPE_LABEL.get(e["typetag"], e["typetag"])))
        if e.get("license"):
            facts.append((_("Licença"), e["license"]))
        return facts

    def draw(self, g):
        r = self.r
        g.backdrop()
        # fundo: screenshot atual, escurecido
        shot_im = self.app.images.get(self.shots[self.shot]) if self.shots else None
        if shot_im is not None:
            g.image(shot_im, 0, 0, T.W, BACK_H, fit="cover", alpha=110)
        g.gradient_v(0, 0, T.W, BACK_H, T.a(T.BG_TOP, 120), T.BG_TOP)

        x = T.MARGIN
        # capa
        cw, ch = 220, 250
        cards.cover(g, self.app, r, x, 40, cw, ch, radius=14)
        # título e ficha
        tx = x + cw + 28
        tw = T.W - tx - T.MARGIN
        p = BY_ID.get(r.platform)
        px = tx
        if p:
            px += cards.platform_tag(g, tx, 46, r.platform, h=26) + 12
            g.text(p.name, px, 59, T.FONT_SEMI, 18, T.MUTED, valign="middle")
        g.text(r.title, tx, 82, T.FONT_BOLD, 34, T.TEXT, max_w=tw)
        fy = 136
        for i, (k, v) in enumerate(self._facts()[:4]):
            col = i % 2
            row = i // 2
            fx = tx + col * (tw // 2)
            g.text(k, fx, fy + row * 50, T.FONT_SEMI, 15, T.MUTED)
            g.text(v, fx, fy + row * 50 + 20, T.FONT_BODY, 18, T.TEXT, max_w=tw // 2 - 16)
        # descrição (resumo)
        desc = r.extra.get("description")
        dy = 246
        if desc:
            lines = g.wrap(desc, T.FONT_BODY, 16, tw)
            for line in lines[:2]:
                g.text(line, tx, dy, T.FONT_BODY, 16, T.TEXT)
                dy += 21
            if len(lines) > 2:
                g.text(_("Y  descrição completa"), tx, dy, T.FONT_SEMI, 14, T.ACCENT2)
        else:
            g.text(_("Sem descrição nesta fonte."), tx, dy, T.FONT_BODY, 16, T.DIM)

        # galeria
        gy = 312
        if self.shots:
            n = min(len(self.shots), 5)
            sw = (T.W - 2 * T.MARGIN - (n - 1) * 12) // 5
            shh = int(sw * 0.75)
            start = max(0, min(self.shot - 2, len(self.shots) - n))
            for k in range(n):
                i = start + k
                sx = x + k * (sw + 12)
                g.rrect(sx, gy, sw, shh, 10, T.SUNKEN)
                im = self.app.images.get(self.shots[i])
                if im is not None:
                    g.push_clip(sx, gy, sw, shh)
                    g.image(im, sx, gy, sw, shh, fit="contain")
                    g.pop_clip()
                if i == self.shot:
                    g.rrect_outline(sx, gy, sw, shh, 10, 3, T.ACCENT2)
            g.text(_("ESQ/DIR imagens  %d/%d") % (self.shot + 1, len(self.shots)), T.W - T.MARGIN, gy - 22,
                   T.FONT_SEMI, 14, T.DIM, align="right")
            oy = gy + shh + 16
        else:
            g.text(_("Sem imagens disponíveis para este jogo."), x, gy, T.FONT_BODY, 16, T.DIM)
            oy = gy + 34

        # opções de download
        g.text(_("Opções de download (%d)") % len(r.options), x, oy, T.FONT_SEMI, 19, T.TEXT)
        ly = oy + 30
        oh = T.H - T.FOOTER_H - ly - 10
        W.panel(g, x, ly, T.W - 2 * T.MARGIN, oh)
        w = T.W - 2 * T.MARGIN
        visible = max(1, (oh - 8) // self.OPT_H)
        start = max(0, min(self.sel - visible + 1, len(r.options) - visible))
        for i in range(start, min(len(r.options), start + visible)):
            o = r.options[i]
            yy = ly + 4 + (i - start) * self.OPT_H
            sel = i == self.sel
            if sel:
                g.rrect(x + 6, yy, w - 12, self.OPT_H - 4, 10, T.PANEL_HI)
                g.rrect(x + 6, yy, 5, self.OPT_H - 4, 2, T.ACCENT)
            g.text(o.source_name or _("Fonte"), x + 26, yy + 6, T.FONT_SEMI, 18, T.TEXT, max_w=300)
            fname = o.extra.get("filename") or o.uris[0].rsplit("/", 1)[-1]
            g.text(fname, x + 26, yy + 30, T.FONT_BODY, 14, T.MUTED, max_w=380, cut="start")
            bits = []
            if o.region:
                bits.append(_(o.region))
            size = o.size_label or titles.human_size(o.file_size)
            bits.append(size or _("tamanho ?"))
            if o.upload_date:
                bits.append(str(o.upload_date)[:10])
            bits.append("checksum" if o.has_checksum else _("sem checksum"))
            state = self._dl_state(o)
            rx = x + w - 24
            if state:
                label, color = state
                lw, __ = g.measure(label, T.FONT_SEMI, 14)
                g.rrect(rx - lw - 20, yy + 14, lw + 20, 26, 13, (color[0], color[1], color[2], 50))
                g.text(label, rx - 10, yy + 27, T.FONT_SEMI, 14, color, align="right", valign="middle")
                rx -= lw + 34
            g.text("  ·  ".join(bits), rx, yy + (self.OPT_H - 4) // 2, T.FONT_BODY, 15,
                   T.MUTED, align="right", valign="middle")

        if self.show_desc:
            self._draw_desc(g)

    def _draw_desc(self, g):
        g.rect(0, 0, T.W, T.H, (0, 0, 0, 180))
        w, h = 820, 560
        x, y = (T.W - w) // 2, (T.H - T.FOOTER_H - h) // 2
        g.rrect(x, y, w, h, 18, T.PANEL)
        g.text(self.r.title, x + 32, y + 26, T.FONT_BOLD, 26, T.TEXT, max_w=w - 64)
        ly = y + 76
        for line in g.wrap(self.r.extra.get("description") or "", T.FONT_BODY, 18, w - 64)[:20]:
            g.text(line, x + 32, ly, T.FONT_BODY, 18, T.TEXT)
            ly += 24

    def hints(self):
        if self.show_desc:
            return [("B", _("Fechar"))]
        return [("A", _("Baixar")), ("SELECT", _("Imagens")), ("Y", _("Descrição")), ("B", _("Voltar"))]
