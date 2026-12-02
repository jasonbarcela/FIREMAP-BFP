"""SQLite access helpers and schema."""
import os
import sqlite3

from flask import current_app, g

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE, role TEXT NOT NULL,
  title TEXT NOT NULL, station TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Active', phone TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS accounts(
  username TEXT PRIMARY KEY, user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
  password_hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reset_tokens(
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  expires REAL NOT NULL, used INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS stations(
  id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, municipality TEXT NOT NULL,
  lat REAL NOT NULL, lng REAL NOT NULL, personnel INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS units(
  id INTEGER PRIMARY KEY, station_id INTEGER NOT NULL REFERENCES stations(id), kind TEXT NOT NULL,
  label TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Available' CHECK(status IN ('Available','Deployed','Out of service')),
  incident_id INTEGER);
CREATE TABLE IF NOT EXISTS incidents(
  id INTEGER PRIMARY KEY, alarm_at TEXT NOT NULL, municipality TEXT NOT NULL, barangay TEXT NOT NULL,
  address TEXT NOT NULL DEFAULT '', type TEXT NOT NULL,
  severity TEXT NOT NULL CHECK(severity IN ('High Risk','Medium Risk','Low Risk')),
  status TEXT NOT NULL DEFAULT 'Open' CHECK(status IN ('Open','Dispatched','Resolved')),
  cause TEXT NOT NULL DEFAULT 'Under investigation', injured INTEGER NOT NULL DEFAULT 0,
  fatalities INTEGER NOT NULL DEFAULT 0, damage_php INTEGER NOT NULL DEFAULT 0, notes TEXT NOT NULL DEFAULT '',
  lat REAL NOT NULL, lng REAL NOT NULL, station_id INTEGER, dispatched_at TEXT, eta_min INTEGER,
  response_min REAL, responders TEXT, created_by TEXT,
  alarm_level TEXT NOT NULL DEFAULT '1st Alarm', arrived_at TEXT, fire_out_at TEXT);
CREATE TABLE IF NOT EXISTS activity(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, who TEXT NOT NULL, text TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_incidents_alarm ON incidents(alarm_at);
"""

# Columns added after the first release. An older bfp.db gets them automatically when the app starts.
NEW_COLUMNS = [("incidents", "alarm_level", "TEXT NOT NULL DEFAULT '1st Alarm'"),
               ("incidents", "arrived_at", "TEXT"), ("incidents", "fire_out_at", "TEXT")]


def _dict_factory(cur, row):
    return {c[0]: row[i] for i, c in enumerate(cur.description)}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = _dict_factory
        g.db.execute("PRAGMA foreign_keys=ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def query(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rows = cur.fetchall()
    cur.close()
    return (rows[0] if rows else None) if one else rows


def execute(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur


def init_db(app, reset=False):
    """Create the database file and load demo data the first time (or when reset=True)."""
    path = app.config["DATABASE"]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if reset and os.path.exists(path):
        os.remove(path)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    for table, col, decl in NEW_COLUMNS:
        if col not in [r[1] for r in con.execute(f"PRAGMA table_info({table})")]:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {decl}")
    if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        from .seed import seed
        seed(con)
    con.commit()
    con.close()
