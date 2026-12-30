"""Stockage propre au portail. Aucun accès aux bases du laboratoire."""
import hashlib
import secrets
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

SCHEMA = """
CREATE TABLE IF NOT EXISTS portal_mode (mode TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS profiles (
    role TEXT PRIMARY KEY, rpm INTEGER NOT NULL, tpm INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, login TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
    role TEXT NOT NULL REFERENCES profiles(role), enabled INTEGER NOT NULL DEFAULT 1,
    salt BLOB NOT NULL, password BLOB NOT NULL, models TEXT NOT NULL,
    rpm INTEGER, tpm INTEGER
);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY, owner TEXT REFERENCES users(id), csrf TEXT, expires INTEGER
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY, at INTEGER, actor TEXT, action TEXT, target TEXT
);
CREATE TABLE IF NOT EXISTS limits (
    bucket TEXT PRIMARY KEY, start INTEGER, count INTEGER
);
"""

MODELS = ("local-qwen-1.7b", "local-qwen-4b")
USER_QUERY = """
SELECT u.id, login, name, u.role, enabled, models, u.rpm AS override_rpm,
       u.tpm AS override_tpm, coalesce(u.rpm,p.rpm) AS rpm, coalesce(u.tpm,p.tpm) AS tpm
FROM users u JOIN profiles p ON u.role=p.role
"""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=32768, r=8, p=3, maxmem=64 * 1024**2)


def add_user(db, login, name, role, password, models):
    salt = secrets.token_bytes(16)
    uid = uuid4().hex
    db.execute("INSERT INTO users (id,login,name,role,salt,password,models) VALUES (?,?,?,?,?,?,?)",
               (uid, login, name, role, salt, password_hash(password, salt), ",".join(models)))
    return uid


def user_data(row):
    return {**row, "models": row["models"].split(",") if row["models"] else []}


def audit(db, actor, action, target=None):
    db.execute("INSERT INTO audit (at,actor,action,target) VALUES (?,?,?,?)",
               (int(time.time()), actor, action, target))


class Store:
    def __init__(self, path):
        self.path = Path(path)

    @contextmanager
    def transaction(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def initialize(self, mode="simulation"):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.transaction() as db:
            db.executescript(SCHEMA)
            db.execute("BEGIN IMMEDIATE")
            existing = db.execute("SELECT mode FROM portal_mode").fetchone()
            if existing is None:
                # Compatibilité avec les bases de démonstration antérieures à la phase 11 bis.
                if mode != "simulation" and db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                    raise ValueError("Base de démonstration incompatible.")
                db.execute("INSERT INTO portal_mode VALUES (?)", (mode,))
            elif existing["mode"] != mode:
                raise ValueError("Base incompatible avec le mode demandé.")
            db.execute("INSERT OR IGNORE INTO profiles VALUES ('student',6,2048),('admin',0,0)")

    def allow(self, bucket, limit, seconds=60):
        now = int(time.time())
        with self.transaction() as db:
            db.execute("DELETE FROM limits WHERE start <= ?", (now - 3600,))
            row = db.execute("SELECT start,count FROM limits WHERE bucket=?", (bucket,)).fetchone()
            if row is None or row["start"] + seconds <= now:
                db.execute("INSERT OR REPLACE INTO limits VALUES (?,?,1)", (bucket, now))
                return True
            if row["count"] >= limit:
                return False
            db.execute("UPDATE limits SET count=count+1 WHERE bucket=?", (bucket,))
            return True
