"""Contrat du simulateur. Aucune connexion réseau ni route d’inférence."""
import hashlib
import secrets
import time

from .store import MODELS

SCHEMA = """
CREATE TABLE IF NOT EXISTS issued (
    alias TEXT PRIMARY KEY, owner TEXT, fingerprint TEXT, models TEXT, expires INTEGER
);
CREATE TABLE IF NOT EXISTS usage (
    owner TEXT, at INTEGER, model TEXT, input INTEGER, output INTEGER, status INTEGER
);
"""


class Unavailable(Exception):
    """Échec certain avant exécution."""


class Uncertain(Exception):
    """État de la demande à vérifier avant toute nouvelle émission."""


class SimulatedGateway:
    def __init__(self, store):
        self.store = store
        self.online = True
        with self.store.transaction() as db:
            db.executescript(SCHEMA)

    def available(self):
        return MODELS if self.online else ()

    def check(self):
        if not self.online:
            raise Unavailable

    def issue(self, owner, alias, models, expires):
        self.check()
        secret = "demo-" + secrets.token_urlsafe(32)
        with self.store.transaction() as db:
            db.execute("INSERT INTO issued VALUES (?,?,?,?,?)",
                       (alias, owner, hashlib.sha256(secret.encode()).hexdigest(), ",".join(models), expires))
        return secret

    def lookup(self, owner, alias):
        self.check()
        with self.store.transaction() as db:
            row = db.execute("SELECT * FROM issued WHERE alias=?", (alias,)).fetchone()
        if row and row["owner"] != owner:
            raise Uncertain
        return row

    def revoke(self, owner, alias):
        self.check()
        with self.store.transaction() as db:
            if db.execute("DELETE FROM issued WHERE alias=? AND owner=?", (alias, owner)).rowcount != 1:
                raise Uncertain

    def models(self, owner, alias):
        row = self.lookup(owner, alias)
        if not row or row["expires"] <= time.time():
            raise Uncertain
        return row["models"].split(",")
