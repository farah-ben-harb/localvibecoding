"""Contrat du simulateur. Aucune connexion réseau ni route d’inférence."""

import hashlib
import json
import secrets
import time

import httpx

from .store import MODELS, USER_QUERY

SCHEMA = """
CREATE TABLE IF NOT EXISTS issued (
    alias TEXT PRIMARY KEY, owner TEXT, fingerprint TEXT, models TEXT, expires INTEGER
);
CREATE INDEX IF NOT EXISTS issued_owner ON issued(owner);
CREATE TABLE IF NOT EXISTS usage (
    owner TEXT, at INTEGER, model TEXT, input INTEGER, output INTEGER, status INTEGER
);
CREATE INDEX IF NOT EXISTS usage_owner ON usage(owner,at);
"""


class Unavailable(Exception):
    """Échec certain avant exécution."""


class Uncertain(Exception):
    """État de la demande à vérifier avant toute nouvelle émission."""


def counters(db, owner, now):
    return db.execute(
        """
        SELECT count(*) AS requests, coalesce(sum(input+output),0) AS tokens
        FROM usage WHERE owner=? AND at>? AND status=200
    """,
        (owner, now - 60),
    ).fetchone()


class SimulatedGateway:
    mode = "simulation"
    agent_origin = "http://127.0.0.1:4000"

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

    def request(self, route, payload):
        """Transport obligatoirement simulé. Pas de clé maître, de proxy ou de redirection."""
        self.check()
        with httpx.Client(transport=httpx.MockTransport(self.handle), trust_env=False,
                          base_url="http://litellm.invalid", timeout=5) as client:
            response = client.post(route, json=payload)
        if response.status_code != 200:
            raise Uncertain
        return response.json()

    def issue(self, owner, alias, models, expires):
        result = self.request("/key/generate", {
            "user_id": owner, "key_alias": alias, "models": models,
            "duration": f"{expires - int(time.time())}s", "max_parallel_requests": 1,
        })
        if not isinstance(result, dict) or result.get("key_alias") != alias or result.get("user_id") != owner:
            raise Uncertain
        return result.get("key")

    def handle(self, request):
        payload = json.loads(request.content)
        if request.method != "POST":
            return httpx.Response(405)
        if request.url.path == "/key/delete":
            aliases = payload["key_aliases"]
            with self.store.transaction() as db:
                if len(aliases) != 1 or db.execute(
                    "DELETE FROM issued WHERE alias=?", (aliases[0],)
                ).rowcount != 1:
                    return httpx.Response(404)
            return httpx.Response(200, json={"deleted_keys": aliases})
        if request.url.path != "/key/generate":
            return httpx.Response(404)
        owner, alias, models = payload["user_id"], payload["key_alias"], payload["models"]
        expires = int(time.time()) + int(payload["duration"].removesuffix("s"))
        secret = "demo-" + secrets.token_urlsafe(32)
        with self.store.transaction() as db:
            db.execute(
                "INSERT INTO issued VALUES (?,?,?,?,?)",
                (
                    alias,
                    owner,
                    hashlib.sha256(secret.encode()).hexdigest(),
                    ",".join(models),
                    expires,
                ),
            )
        return httpx.Response(200, json={"key": secret, "key_alias": alias, "user_id": owner})

    def lookup(self, owner, alias):
        self.check()
        with self.store.transaction() as db:
            row = db.execute("SELECT * FROM issued WHERE alias=?", (alias,)).fetchone()
        if row and row["owner"] != owner:
            raise Uncertain
        return row

    def revoke(self, owner, alias):
        if self.lookup(owner, alias) is None:
            raise Uncertain
        result = self.request("/key/delete", {"key_aliases": [alias]})
        if not isinstance(result, dict) or result.get("deleted_keys") != [alias]:
            raise Uncertain

    def models(self, owner, alias):
        row = self.lookup(owner, alias)
        if not row or row["expires"] <= time.time():
            raise Uncertain
        return row["models"].split(",")

    def simulate_usage(self, owner, alias, model, input_tokens, output_tokens):
        """Exercice du contrat de quota dans les tests, sans requête d’inférence."""
        self.check()
        if min(input_tokens, output_tokens) < 0:
            raise ValueError
        now = int(time.time())
        with self.store.transaction() as db:
            row = db.execute(
                "SELECT * FROM issued WHERE owner=? AND alias=?", (owner, alias)
            ).fetchone()
            user = db.execute(
                USER_QUERY + " WHERE u.id=? AND enabled=1", (owner,)
            ).fetchone()
            if not row or not user or row["expires"] <= now:
                return 401
            if model not in row["models"].split(",") or model not in user[
                "models"
            ].split(","):
                return 403
            used = counters(db, owner, now)
            if (
                used["requests"] >= user["rpm"]
                or used["tokens"] + input_tokens + output_tokens > user["tpm"]
            ):
                db.execute(
                    "INSERT INTO usage VALUES (?,?,?,0,0,429)", (owner, now, model)
                )
                return 429
            db.execute(
                "INSERT INTO usage VALUES (?,?,?,?,?,200)",
                (owner, now, model, input_tokens, output_tokens),
            )
            return 200
