"""Bảng, nâng cấp database cũ và kết nối theo từng request."""
import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE NOT NULL,
  pw TEXT NOT NULL, created REAL NOT NULL, ver INTEGER DEFAULT 0, banned INTEGER DEFAULT 0, admin INTEGER DEFAULT 0, recovery TEXT);
CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  level_key TEXT NOT NULL, kind TEXT, arg TEXT, started REAL NOT NULL,
  won INTEGER DEFAULT 0, moves INTEGER, pushes INTEGER, seconds REAL, stars INTEGER, moved INTEGER DEFAULT 0, assisted INTEGER DEFAULT 0, path TEXT, fast INTEGER DEFAULT 0, active REAL, beat REAL);
CREATE TABLE IF NOT EXISTS maps(id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
  name TEXT NOT NULL, xsb TEXT NOT NULL,
  hidden INTEGER DEFAULT 0, approved INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS reports(map_id INTEGER NOT NULL, user_id INTEGER NOT NULL, at REAL NOT NULL,
  PRIMARY KEY(map_id, user_id));
CREATE TABLE IF NOT EXISTS seen(user_id INTEGER NOT NULL, level_key TEXT NOT NULL, PRIMARY KEY(user_id, level_key));
CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, admin TEXT NOT NULL, action TEXT NOT NULL, detail TEXT, at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS duels(id INTEGER PRIMARY KEY, code TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, arg TEXT NOT NULL,
  p1 INTEGER NOT NULL, p2 INTEGER, created REAL NOT NULL, start REAL, m1 INTEGER DEFAULT 0, m2 INTEGER DEFAULT 0,
  on1 INTEGER DEFAULT 0, on2 INTEGER DEFAULT 0, winner INTEGER, path1 TEXT, path2 TEXT);
CREATE INDEX IF NOT EXISTS runs_board ON runs(level_key, won, moves, seconds);
"""


def init_db(db_path):
    with sqlite3.connect(db_path) as c:
        c.executescript(SCHEMA)
        # database tạo từ bản cũ thiếu cột thì thêm vào
        for table, col, ddl in (
            ("runs", "moved", "INTEGER DEFAULT 0"), ("runs", "assisted", "INTEGER DEFAULT 0"),
            ("runs", "path", "TEXT"), ("runs", "fast", "INTEGER DEFAULT 0"), ("runs", "active", "REAL"), ("runs", "beat", "REAL"), ("users", "ver", "INTEGER DEFAULT 0"),
            ("users", "banned", "INTEGER DEFAULT 0"), ("users", "admin", "INTEGER DEFAULT 0"), ("users", "recovery", "TEXT"),
            ("duels", "path1", "TEXT"), ("duels", "path2", "TEXT"),
            ("maps", "hidden", "INTEGER DEFAULT 0"), ("maps", "approved", "INTEGER DEFAULT 0")):
            if col not in [r[1] for r in c.execute(f"PRAGMA table_info({table})")]:
                c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")


def db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DB"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close(_):
    if "db" in g:
        g.db.close()
