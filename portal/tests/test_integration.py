"""Exercices du portail avec le véritable client HTTP et un transport mémoire."""

import json
import secrets
import shutil
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from portal.app import create_app
from portal.keys import recover_after_restart
from portal.litellm import LiteLLMClient, identity
from portal.store import MODELS, Store, add_user
from portal.tests.test_litellm import Proxy

ORIGIN = "https://portal.invalid"


class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.fixture = Store(Path(directory.name) / "fixture.sqlite3")
        cls.fixture.initialize("litellm")
        cls.passwords = {
            login: secrets.token_urlsafe(24) for login in ("admin", "alice", "bob")
        }
        with cls.fixture.transaction() as db:
            for login, password in cls.passwords.items():
                role = "admin" if login == "admin" else "student"
                models = (
                    ()
                    if login == "admin"
                    else MODELS
                    if login == "alice"
                    else MODELS[:1]
                )
                add_user(db, login, login, role, password, models)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Store(Path(directory.name) / "test.sqlite3")
        shutil.copyfile(self.fixture.path, self.store.path)
        # Même une erreur de câblage ne doit pas ouvrir une connexion réseau.
        guard = patch.object(
            httpx.HTTPTransport,
            "handle_request",
            side_effect=AssertionError("Réseau interdit"),
        )
        guard.start()
        self.addCleanup(guard.stop)
        self.proxy = Proxy()
        self.credential = secrets.token_urlsafe(32)
        self.gateway = LiteLLMClient(
            self.credential, transport=httpx.MockTransport(self.proxy.handle)
        )
        self.app = create_app(self.store, origin=ORIGIN, gateway=self.gateway)
        self.client, self.owner = self.login("alice")
        self.uid = identity(self.owner)

    def login(self, name):
        client = TestClient(self.app, base_url=ORIGIN, headers={"Origin": ORIGIN})
        self.addCleanup(client.close)
        response = client.post(
            "/api/login", json={"login": name, "password": self.passwords[name]}
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("Secure", response.headers["set-cookie"])
        client.headers["X-CSRF-Token"] = response.json()["csrf"]
        return client, response.json()["user"]["id"]

    def post(self, path="/api/keys", client=None, **extra):
        return (client or self.client).post(
            path, json={"id": secrets.token_hex(16), **extra}
        )

    def activity_page(self, uid, page=1, pages=1):
        day = datetime.now(UTC).date() - timedelta(days=page - 1)
        values = {
            "api_requests": 3,
            "prompt_tokens": 10,
            "completion_tokens": 15,
            "failed_requests": 1,
        }
        details = {"metrics": values, "metadata": {"secret": self.credential}}
        return {
            "metadata": {"page": page, "total_pages": pages, "has_more": page < pages},
            "results": [
                {
                    "date": day.isoformat(),
                    "metrics": values,
                    "breakdown": {
                        "entities": {uid: details},
                        "model_groups": {MODELS[0]: details},
                        "api_keys": {self.credential: details},
                    },
                }
            ],
        }

    def test_paged_activity_and_scoped_admin_totals(self):
        self.assertEqual(self.post().status_code, 200)
        other, bob = self.login("bob")
        self.assertEqual(self.post(client=other).status_code, 200)
        self.proxy.activity[self.uid] = [
            self.activity_page(self.uid, p, 2) for p in (1, 2)
        ]
        self.proxy.activity[identity(bob)] = [self.activity_page(identity(bob))]
        response = self.client.get("/api/dashboard")
        self.assertNotIn(self.credential, response.text)
        data = response.json()
        self.assertEqual(data["source"], "mock")
        self.assertIsNone(data["window"])
        self.assertIsNone(data["online"])
        self.assertEqual(len(data["usage"]), 2)
        self.assertEqual(data["usage"][0]["input"], 10)
        self.assertNotIn("exceeded", data["usage"][0])
        calls = [c[2] for c in self.proxy.calls if c[1] == "/user/daily/activity"]
        self.assertEqual([c["user_id"] for c in calls], [self.uid, self.uid])
        self.assertEqual([c["page"] for c in calls], ["1", "2"])
        admin, _ = self.login("admin")
        result = admin.get("/api/dashboard").json()
        self.assertEqual(sum(r["requests"] for r in result["usage"]), 9)
        self.proxy.activity.pop(identity(bob))
        self.assertIsNone(admin.get("/api/dashboard").json()["usage"])

    def test_activity_rejects_foreign_or_incomplete_pages(self):
        self.assertEqual(self.post().status_code, 200)
        self.proxy.activity[self.uid] = [
            self.activity_page(identity(secrets.token_hex(16)))
        ]
        self.assertIsNone(self.client.get("/api/dashboard").json()["usage"])
        self.proxy.activity[self.uid] = [
            self.activity_page(self.uid, 1, 2),
            self.activity_page(self.uid, 1, 2),
        ]
        self.assertIsNone(self.client.get("/api/dashboard").json()["usage"])
        self.proxy.activity[self.uid] = [self.activity_page(self.uid)]
        self.proxy.activity[self.uid][0]["results"][0]["metrics"]["prompt_tokens"] = -1
        self.assertIsNone(self.client.get("/api/dashboard").json()["usage"])
        self.proxy.activity[self.uid] = [
            {
                "results": [],
                "metadata": {"page": 1, "total_pages": 0, "has_more": False},
            }
        ]
        self.assertEqual(self.client.get("/api/dashboard").json()["usage"], [])

    def test_explicit_mode_and_store_separation(self):
        self.assertEqual(self.client.get("/health").json(), {"mode": "litellm"})
        with self.assertRaises(ValueError):
            create_app(self.store)
        with self.assertRaises(ValueError):
            create_app(self.store, gateway=False)
        self.assertEqual(self.post(days=7).status_code, 422)
        self.assertFalse(self.proxy.calls)
        with self.store.transaction() as db:
            self.assertIsNone(
                db.execute("SELECT 1 FROM sqlite_master WHERE name='issued'").fetchone()
            )

    def test_network_mode_rejects_plaintext_portal(self):
        with self.assertRaises(ValueError):
            create_app(self.store, gateway=LiteLLMClient(self.credential))

    def test_admin_disables_and_revokes_litellm_key(self):
        admin, _ = self.login("admin")
        key = self.post().json()
        path = f"/api/admin/users/{self.owner}/disable"
        self.assertEqual(self.post(path, admin).status_code, 200)
        self.assertFalse(self.gateway.lookup(self.owner, key["alias"]))
        self.assertEqual(self.client.get("/api/session").status_code, 401)
        self.assertEqual(self.post().status_code, 401)

    def test_one_key_for_both_agents_and_student_isolation(self):
        result = self.post()
        self.assertEqual(result.status_code, 200)
        key = result.json()
        self.assertLessEqual(key["expires"], int(time.time()) + 900)
        self.assertEqual(self.post().status_code, 409)
        for agent in ("claude", "opencode"):
            data = {
                "alias": key["alias"],
                "model": MODELS[0],
                "agent": agent,
                "shell": "powershell",
            }
            response = self.client.post("/api/wizard/configure", json=data)
            self.assertEqual(response.status_code, 200)
            self.assertIn("127.0.0.1:4103", response.text)
            self.assertNotIn("4102", response.text)
            self.assertNotIn(key["secret"], response.text)
            self.assertEqual(
                self.client.post("/api/wizard/check", json=data).json()["route"],
                "GET /key/list",
            )
        other, _ = self.login("bob")
        self.assertEqual(other.get("/api/keys").json(), [])
        self.assertEqual(
            self.post(f"/api/keys/{key['alias']}/revoke", other).status_code, 403
        )
        self.assertEqual(other.post("/api/wizard/check", json=data).status_code, 403)
        self.assertEqual(
            self.post(f"/api/admin/users/{self.owner}/sync", other).status_code, 403
        )
        admin, _ = self.login("admin")
        self.assertEqual(self.post(client=admin).status_code, 403)
        self.assertEqual(
            self.post(f"/api/keys/{key['alias']}/revoke", admin).status_code, 200
        )
        for path in ("/api/keys", "/api/admin/audit", "/api/session"):
            response = admin.get(path)
            self.assertNotIn(key["secret"], response.text)
            self.assertNotIn(self.credential, response.text)
        self.assertNotIn(key["secret"].encode(), self.store.path.read_bytes())
        self.assertNotIn(self.credential.encode(), self.store.path.read_bytes())

    def test_concurrent_rotations_and_replay(self):
        first = self.post().json()
        path = f"/api/keys/{first['alias']}/rotate"
        with ThreadPoolExecutor(max_workers=4) as pool:
            outcomes = list(pool.map(lambda _: self.post(path).status_code, range(4)))
        self.assertEqual(sorted(outcomes), [200, 409, 409, 409])
        self.assertEqual(len(self.proxy.keys), 1)
        writes = [c[1] for c in self.proxy.calls if c[0] == "POST"]
        self.assertEqual(
            writes, ["/user/new", "/key/generate", "/key/delete", "/key/generate"]
        )
        new_key = next(iter(self.proxy.keys.values()))
        self.assertEqual(new_key["user_id"], self.uid)
        self.assertEqual(new_key["tpm_limit"], 2048)
        self.assertEqual(new_key["rpm_limit"], 6)
        self.assertEqual(self.post(path).status_code, 409)
        self.assertEqual(self.post().status_code, 409)

    def test_uncertain_create_and_readback(self):
        def lose(request):
            if request.url.path == "/key/generate":
                self.proxy.failure = None
                self.proxy.respond(request.url.path, json.loads(request.content))
                raise httpx.ReadTimeout(self.credential)

        self.proxy.failure = lose
        result = self.post()
        self.assertEqual(result.status_code, 503)
        self.assertNotIn(self.credential, result.text)
        self.assertNotIn(self.proxy.secret, result.text)
        self.assertEqual(self.post().status_code, 409)
        pending = self.client.get("/api/keys").json()[0]
        self.assertEqual(pending["state"], "uncertain")
        self.assertEqual(
            self.post(f"/api/keys/{pending['alias']}/reconcile").status_code, 200
        )
        self.assertFalse(self.proxy.keys)
        self.assertEqual(self.post().status_code, 200)

    def test_absence_does_not_prove_a_late_creation_failed(self):
        self.proxy.failure = lambda request: (
            httpx.Response(429, json={"detail": self.credential})
            if request.url.path == "/key/generate"
            else None
        )
        self.assertEqual(self.post().status_code, 503)
        self.proxy.failure = None
        alias = self.client.get("/api/keys").json()[0]["alias"]
        self.assertEqual(self.post(f"/api/keys/{alias}/reconcile").status_code, 503)
        recover_after_restart(self.store)
        self.assertEqual(self.post().status_code, 409)
        self.assertEqual(sum(c[1] == "/key/generate" for c in self.proxy.calls), 1)

    def test_lost_rotation_reply_and_stale_request(self):
        old = self.post().json()
        path = f"/api/keys/{old['alias']}/rotate"

        def lost(request):
            if request.url.path == "/key/generate":
                self.proxy.failure = None
                self.proxy.respond(request.url.path, json.loads(request.content))
                raise httpx.ReadTimeout("Lost response")

        self.proxy.failure = lost
        self.assertEqual(self.post(path).status_code, 503)
        self.assertEqual(self.post(path).status_code, 409)
        self.assertEqual(self.post().status_code, 409)
        keys = self.client.get("/api/keys").json()
        self.assertEqual([k["state"] for k in keys], ["uncertain", "revoked"])
        self.assertEqual(
            self.post(f"/api/keys/{keys[0]['alias']}/reconcile").status_code, 200
        )
        self.assertEqual(self.post().status_code, 200)

    def test_profile_changes_and_readback(self):
        key = self.post().json()
        admin, _ = self.login("admin")
        path = f"/api/admin/users/{self.owner}"
        changes = {
            "models": [MODELS[0]],
            "enabled": True,
            "quota": {"rpm": 3, "tpm": 512},
        }
        self.assertEqual(admin.put(path, json=changes).status_code, 409)
        self.assertEqual(self.post(f"/api/keys/{key['alias']}/revoke").status_code, 200)
        self.assertEqual(admin.put(path, json=changes).status_code, 200)
        self.assertEqual(self.post(path + "/sync", admin).status_code, 200)
        self.assertEqual(self.proxy.users[self.uid]["tpm_limit"], 512)
        self.client, _ = self.login("alice")
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(next(iter(self.proxy.keys.values()))["models"], [MODELS[0]])

    def test_unconfirmed_identity_is_not_recreated(self):
        def lost(request):
            if request.url.path == "/user/new":
                self.proxy.failure = None
                self.proxy.respond(request.url.path, json.loads(request.content))
                raise httpx.ReadTimeout("Réponse perdue")

        self.proxy.failure = lost
        self.assertEqual(self.post().status_code, 503)
        self.assertEqual(self.post().status_code, 409)
        admin, _ = self.login("admin")
        self.assertEqual(
            self.post(f"/api/admin/users/{self.owner}/sync", admin).status_code, 200
        )
        self.assertEqual(self.post().status_code, 200)
        self.assertEqual(sum(c[1] == "/user/new" for c in self.proxy.calls), 1)
