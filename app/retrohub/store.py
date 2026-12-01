"""Banco SQLite do RetroHub (fontes e itens indexados).

Cada thread usa sua própria conexão (o SQLite exige isso). Modo WAL permite
ler (pesquisa) enquanto outra thread grava (sincronização).
"""
import json
import logging
import os
import sqlite3
import threading
import time

log = logging.getLogger("retrohub.store")

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS sources (
    id INTEGER PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    name TEXT,
    enabled INTEGER NOT NULL DEFAULT 1,
    builtin INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'pending',
    error TEXT,
    etag TEXT,
    last_modified TEXT,
    synced_at REAL,
    full_synced_at REAL,
    item_count INTEGER NOT NULL DEFAULT 0,
    skipped_count INTEGER NOT NULL DEFAULT 0,
    added_at REAL
);
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY,
    source_id INTEGER NOT NULL REFERENCES sources(id) ON DELETE CASCADE,
    ext_id TEXT NOT NULL,
    title TEXT NOT NULL,
    norm TEXT NOT NULL,
    platform TEXT,
    region TEXT,
    uris TEXT NOT NULL,
    file_size INTEGER,
    size_label TEXT,
    upload_date TEXT,
    crc32 TEXT, md5 TEXT, sha1 TEXT,
    extra TEXT,
    UNIQUE (source_id, ext_id)
);
CREATE INDEX IF NOT EXISTS idx_items_norm ON items(norm);
CREATE INDEX IF NOT EXISTS idx_items_platform ON items(platform);
CREATE INDEX IF NOT EXISTS idx_items_sha1 ON items(sha1);
CREATE INDEX IF NOT EXISTS idx_items_md5 ON items(md5);
CREATE INDEX IF NOT EXISTS idx_items_crc ON items(crc32);
CREATE INDEX IF NOT EXISTS idx_items_date ON items(upload_date);
"""

ITEM_COLS = ("source_id", "ext_id", "title", "norm", "platform", "region", "uris", "file_size",
             "size_label", "upload_date", "crc32", "md5", "sha1", "extra")


class Store(object):
    def __init__(self, data_dir):
        self.path = os.path.join(data_dir, "retrohub.db")
        self._local = threading.local()
        self._write_lock = threading.Lock()
        with self.conn() as c:
            c.executescript(SCHEMA)
            c.execute("INSERT OR IGNORE INTO meta(key, value) VALUES ('schema', ?)", (str(SCHEMA_VERSION),))

    def conn(self):
        c = getattr(self._local, "conn", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=15)
            c.row_factory = sqlite3.Row
            c.execute("PRAGMA foreign_keys = ON")
            c.execute("PRAGMA journal_mode = WAL")
            c.execute("PRAGMA synchronous = NORMAL")
            c.execute("PRAGMA cache_size = -4000")   # ~4 MB de cache por conexão
            self._local.conn = c
        return c

    # ------------------------------------------------------------------ sources
    def sources(self):
        return [dict(r) for r in self.conn().execute("SELECT * FROM sources ORDER BY builtin DESC, id")]

    def source(self, sid):
        r = self.conn().execute("SELECT * FROM sources WHERE id = ?", (sid,)).fetchone()
        return dict(r) if r else None

    def source_by_url(self, url):
        r = self.conn().execute("SELECT * FROM sources WHERE url = ?", (url,)).fetchone()
        return dict(r) if r else None

    def add_source(self, url, kind, name=None, builtin=False, enabled=True):
        with self._write_lock, self.conn() as c:
            cur = c.execute("INSERT INTO sources(url, kind, name, builtin, enabled, added_at) VALUES (?,?,?,?,?,?)",
                            (url, kind, name, 1 if builtin else 0, 1 if enabled else 0, time.time()))
            return cur.lastrowid

    def update_source(self, sid, **fields):
        if not fields:
            return
        keys = sorted(fields)
        with self._write_lock, self.conn() as c:
            c.execute("UPDATE sources SET %s WHERE id = ?" % ", ".join("%s = ?" % k for k in keys),
                      [fields[k] for k in keys] + [sid])

    def remove_source(self, sid):
        with self._write_lock, self.conn() as c:
            c.execute("DELETE FROM items WHERE source_id = ?", (sid,))
            c.execute("DELETE FROM sources WHERE id = ?", (sid,))

    # ------------------------------------------------------------------ items
    def replace_items(self, sid, items):
        """Substitui todos os itens de uma fonte (sincronização completa)."""
        with self._write_lock, self.conn() as c:
            c.execute("DELETE FROM items WHERE source_id = ?", (sid,))
            self._insert(c, sid, items)
            n = c.execute("SELECT COUNT(*) FROM items WHERE source_id = ?", (sid,)).fetchone()[0]
        return n

    def upsert_items(self, sid, items):
        """Insere/atualiza itens (sincronização incremental)."""
        with self._write_lock, self.conn() as c:
            self._insert(c, sid, items, replace=True)
            n = c.execute("SELECT COUNT(*) FROM items WHERE source_id = ?", (sid,)).fetchone()[0]
        return n

    def _insert(self, c, sid, items, replace=False):
        sql = "INSERT %s INTO items(%s) VALUES (%s)" % (
            "OR REPLACE" if replace else "OR IGNORE", ", ".join(ITEM_COLS), ", ".join("?" * len(ITEM_COLS)))
        rows = []
        for it in items:
            rows.append((sid, it["ext_id"], it["title"], it["norm"], it.get("platform"), it.get("region"),
                         json.dumps(it["uris"]), it.get("file_size"), it.get("size_label"),
                         it.get("upload_date"), it.get("crc32"), it.get("md5"), it.get("sha1"),
                         json.dumps(it.get("extra") or {}, ensure_ascii=False)))
        c.executemany(sql, rows)

    def delete_missing(self, sid, keep_ext_ids):
        """Apaga os itens da fonte cujo ext_id não está em keep_ext_ids. Retorna quantos."""
        with self._write_lock, self.conn() as c:
            c.execute("CREATE TEMP TABLE IF NOT EXISTS keep_ids (ext_id TEXT PRIMARY KEY)")
            c.execute("DELETE FROM keep_ids")
            c.executemany("INSERT OR IGNORE INTO keep_ids(ext_id) VALUES (?)", [(x,) for x in keep_ext_ids])
            n = c.execute("DELETE FROM items WHERE source_id = ? AND ext_id NOT IN (SELECT ext_id FROM keep_ids)",
                          (sid,)).rowcount
            c.execute("DELETE FROM keep_ids")
        return n

    def existing_ext_ids(self, sid, ext_ids):
        if not ext_ids:
            return set()
        q = "SELECT ext_id FROM items WHERE source_id = ? AND ext_id IN (%s)" % ",".join("?" * len(ext_ids))
        return set(r[0] for r in self.conn().execute(q, [sid] + list(ext_ids)))

    def query_items(self, tokens, platform=None, limit=400, order="norm"):
        sql = ["SELECT i.*, s.name AS source_name FROM items i JOIN sources s ON s.id = i.source_id",
               "WHERE s.enabled = 1"]
        args = []
        for t in tokens:
            sql.append("AND i.norm LIKE ?")
            args.append("%" + t + "%")
        if platform:
            sql.append("AND i.platform = ?")
            args.append(platform)
        sql.append("ORDER BY i.upload_date DESC" if order == "recent" else "ORDER BY i.norm, i.upload_date DESC")
        sql.append("LIMIT ?")
        args.append(limit)
        return [dict(r) for r in self.conn().execute(" ".join(sql), args)]

    def platform_counts(self):
        q = ("SELECT i.platform, COUNT(*) FROM items i JOIN sources s ON s.id = i.source_id "
             "WHERE s.enabled = 1 GROUP BY i.platform")
        return dict((r[0], r[1]) for r in self.conn().execute(q))

    def close(self):
        c = getattr(self._local, "conn", None)
        if c is not None:
            c.close()
            self._local.conn = None
