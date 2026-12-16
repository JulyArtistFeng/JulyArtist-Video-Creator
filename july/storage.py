"""SQLite is the authoritative ledger. Runtime files are disposable until sealed."""
import hashlib
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager
from pathlib import Path


def encode(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, allow_nan=False)


def save(path, obj):
    tmp = path.with_suffix(".tmp-" + uuid.uuid4().hex)
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False), "utf-8")
    os.replace(tmp, path)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


class Studio:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / "studio.sqlite", timeout=15, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA journal_mode=WAL;
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS jobs(
          id TEXT PRIMARY KEY, state TEXT NOT NULL, created REAL, topic TEXT, series TEXT,
          config TEXT, seal TEXT, receipt TEXT UNIQUE, slot TEXT UNIQUE, updated REAL);
        CREATE TABLE IF NOT EXISTS events(
          seq INTEGER PRIMARY KEY, job TEXT REFERENCES jobs(id), stamp REAL,
          role TEXT, status TEXT, payload TEXT);
        CREATE TABLE IF NOT EXISTS costs(
          job TEXT REFERENCES jobs(id), provider TEXT, cents INTEGER CHECK(cents>=0), stamp REAL);
        CREATE TABLE IF NOT EXISTS metrics(
          job TEXT REFERENCES jobs(id), observed INTEGER, plays INTEGER, likes INTEGER,
          comments INTEGER, shares INTEGER, complete REAL, source TEXT, PRIMARY KEY(job,observed));
        CREATE TABLE IF NOT EXISTS memory(
          series TEXT PRIMARY KEY, samples INTEGER, plays INTEGER, lift REAL, next_action TEXT);
        """)

    @contextmanager
    def atomic(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def create(self, cfg, slot=None):
        jid = uuid.uuid4().hex[:16]
        now = time.time()
        with self.atomic():
            self.db.execute("INSERT INTO jobs(id,state,created,config,slot,updated) VALUES(?,?,?,?,?,?)",
                            (jid, "queued", now, encode(cfg), slot, now))
            self.event(jid, "orchestrator", "queued", {"slot": slot})
        return jid

    def job(self, jid):
        row = self.db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        if not row:
            raise ValueError("任务不存在")
        return dict(row)

    def transition(self, jid, old, new, **fields):
        if set(fields) - {"topic", "series", "seal", "receipt"}:
            raise ValueError("unknown job field")
        updates = "".join(", " + k + "=?" for k in fields)
        changed = self.db.execute("UPDATE jobs SET state=?, updated=?" + updates +
                                  " WHERE id=? AND state=?", (new, time.time(), *fields.values(), jid, old))
        if changed.rowcount != 1:
            raise ValueError("任务状态已改变或操作顺序不正确")
        self.event(jid, "orchestrator", new, {"from": old})

    def event(self, jid, role, status, obj):
        self.db.execute("INSERT INTO events(job,stamp,role,status,payload) VALUES(?,?,?,?,?)",
                        (jid, time.time(), role, status, encode(obj)))

    def charge(self, jid, name, cents):
        """Only zero-price adapters are shipped. Never assume missing usage means zero."""
        with self.atomic():
            cap = json.loads(self.job(jid)["config"])["budget_cents"]
            spent = self.total(jid)
            if type(cents) is not int or not 0 <= cents <= cap - spent:
                raise ValueError("超过预算或未报价")
            if cents:
                raise PermissionError("未启用付费供应商")
            self.db.execute("INSERT INTO costs VALUES(?,?,?,?)", (jid, name, cents, time.time()))

    def total(self, jid):
        return self.db.execute("SELECT coalesce(sum(cents),0) FROM costs WHERE job=?", (jid,)).fetchone()[0]

    def history(self, jid):
        return [dict(row) | {"payload": json.loads(row["payload"])} for row in
                self.db.execute("SELECT * FROM events WHERE job=? ORDER BY seq", (jid,))]

    def folder(self, jid):
        self.job(jid)
        return self.root / jid
