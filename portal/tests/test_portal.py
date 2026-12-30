import secrets
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from portal.app import ORIGIN, create_app
from portal.bootstrap import DEMO, seed
from portal.gateway import Unavailable
from portal.keys import recover_after_restart
from portal.store import Store


class PortalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.fixture = Store(Path(directory.name) / "fixture.sqlite3")
        cls.passwords = {login: secrets.token_urlsafe(24) for login, *_ in DEMO}
        seed(cls.fixture, cls.passwords)

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Store(Path(directory.name) / "demo.sqlite3")
        shutil.copyfile(self.fixture.path, self.store.path)
        self.app = create_app(self.store)
        self.client = self.new_client()

    def new_client(self):
        client = TestClient(self.app, base_url=ORIGIN, headers={"Origin": ORIGIN})
        self.addCleanup(client.close)
        return client

    def login(self, name="camille", client=None):
        client = client or self.client
        response = client.post(
            "/api/login", json={"login": name, "password": self.passwords[name]}
        )
        self.assertEqual(response.status_code, 200)
        client.headers["X-CSRF-Token"] = response.json()["csrf"]
        return response

    def test_web_assets_and_csp(self):
        for path in ("/", "/assets/portal.css", "/assets/portal.js"):
            response = self.client.get(path)
            self.assertEqual(response.status_code, 200)
            self.assertIn("frame-ancestors 'none'", response.headers["content-security-policy"])
            self.assertNotIn("access-control-allow-origin", response.headers)

    def test_local_mode(self):
        self.assertEqual(self.client.get("/health").json(), {"mode": "simulation"})
        self.assertEqual(self.client.get("/api/session").status_code, 401)

    def operation(self, **params):
        return {"id": secrets.token_hex(16), **params}

    def issue(self):
        response = self.client.post("/api/keys", json=self.operation(days=7))
        self.assertEqual(response.status_code, 200)
        return response.json()

    def test_dashboard_and_admin(self):
        uid = self.login().json()["user"]["id"]
        student = self.client.get("/api/dashboard").json()
        self.assertNotIn("users", student)
        self.assertEqual(self.client.get("/api/admin/audit").status_code, 403)
        self.assertEqual(self.client.put("/api/admin/profile", json={"rpm": 4, "tpm": 1200}).status_code, 403)
        key = self.issue()
        other = self.new_client()
        self.login("admin", other)
        overview = other.get("/api/dashboard").json()
        self.assertGreater(sum(r["requests"] for r in overview["usage"]),
                           sum(r["requests"] for r in student["usage"]))
        self.assertEqual(other.post("/api/keys", json=self.operation(days=7)).status_code, 403)
        self.assertEqual(other.put("/api/admin/profile", json={"rpm": 4, "tpm": 1200}).status_code, 200)
        self.assertEqual(self.client.get("/api/session").json()["user"]["rpm"], 4)
        changes = {"models": [], "enabled": False, "quota": {"rpm": 2, "tpm": 1024}}
        self.assertEqual(other.put(f"/api/admin/users/{uid}", json=changes).status_code, 409)
        self.assertEqual(other.post(f"/api/keys/{key['alias']}/revoke", json=self.operation()).status_code, 200)
        self.assertEqual(other.put(f"/api/admin/users/{uid}", json=changes).status_code, 200)
        self.assertEqual(self.client.get("/api/dashboard").status_code, 401)
        self.assertNotIn(key["secret"], other.get("/api/admin/audit").text)

    def test_admin_create_student(self):
        self.login("admin")
        data = {"login": "test.user", "name": "Test Étudiant", "password": secrets.token_urlsafe(24)}
        self.assertEqual(self.client.post("/api/admin/users", json=data).status_code, 200)
        self.assertEqual(self.client.post("/api/admin/users", json=data).status_code, 409)
        self.assertNotIn(data["password"], self.client.get("/api/dashboard").text)
        self.assertNotIn(data["password"], self.client.get("/api/admin/audit").text)

    def test_both_agents_same_key(self):
        self.login()
        key = self.issue()
        data = {"alias": key["alias"], "model": "local-qwen-4b"}
        for agent, variable in (("claude", "ANTHROPIC_AUTH_TOKEN"), ("opencode", "LAB_OPENCODE_KEY")):
            for shell in ("powershell", "linux", "macos"):
                payload = dict(data, agent=agent, shell=shell)
                response = self.client.post("/api/wizard/configure", json=payload)
                self.assertEqual(response.status_code, 200)
                self.assertNotIn(key["secret"], response.text)
                self.assertIn(variable, response.json()["commands"])
                self.assertIn("127.0.0.1:4000", response.json()["endpoint"])
                self.assertEqual(self.client.post("/api/wizard/check", json=payload).status_code, 200)
        other = self.new_client()
        self.login("nora", other)
        self.assertEqual(other.post("/api/wizard/check", json=payload).status_code, 403)
        self.app.state.gateway.online = False
        self.assertEqual(self.client.post("/api/wizard/check", json=payload).status_code, 503)

    def test_model_restrictions(self):
        self.login("nora")
        data = {"alias": self.issue()["alias"], "model": "local-qwen-4b", "agent": "claude", "shell": "linux"}
        self.assertEqual(self.client.post("/api/wizard/configure", json=data).status_code, 403)
        self.assertEqual(self.client.post("/api/wizard/check", json=data).status_code, 403)

    def test_quota_across_renewals(self):
        uid = self.login().json()["user"]["id"]
        gateway = self.app.state.gateway
        key = self.issue()
        model = "local-qwen-1.7b"
        self.assertEqual(
            gateway.simulate_usage(uid, key["alias"], model, 2000, 48), 200
        )
        for _ in range(2):
            new = self.client.post(
                "/api/keys/" + key["alias"] + "/rotate", json=self.operation(days=1)
            )
            self.assertEqual(new.status_code, 200)
            self.assertEqual(
                gateway.simulate_usage(uid, key["alias"], model, 1, 1), 401
            )
            key = new.json()
            self.assertEqual(
                gateway.simulate_usage(uid, key["alias"], "local-qwen-4b", 1, 1), 429
            )

    def test_duplicate_and_owner(self):
        self.login()
        data = self.operation(days=1)
        result = self.client.post("/api/keys", json=data).json()
        alias = result["alias"]
        self.assertEqual(self.client.post("/api/keys", json=data).status_code, 409)
        other = self.new_client()
        self.login("nora", other)
        self.assertEqual(other.get("/api/keys").json(), [])
        self.assertEqual(
            other.post(f"/api/keys/{alias}/revoke", json=self.operation()).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                f"/api/keys/{alias}/revoke", json=self.operation()
            ).status_code,
            200,
        )
        self.assertEqual(self.client.post("/api/keys", json=data).status_code, 409)
        self.assertNotIn(result["secret"], self.client.get("/api/keys").text)
        self.assertNotIn(result["secret"].encode(), self.store.path.read_bytes())

    def test_concurrent_issue_and_rotation(self):
        self.login()
        endpoint = "/api/keys"
        for _ in range(2):
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(
                    pool.map(
                        lambda _, path=endpoint: self.client.post(
                            path, json=self.operation(days=7)
                        ),
                        range(4),
                    )
                )
            self.assertEqual(
                sorted(r.status_code for r in results), [200, 409, 409, 409]
            )
            alias = next(r.json()["alias"] for r in results if r.status_code == 200)
            self.assertEqual(self.client.get("/api/keys").json()[0]["alias"], alias)
            endpoint = f"/api/keys/{alias}/rotate"

    def test_lost_response_and_recovery(self):
        self.login()
        gateway = self.app.state.gateway
        create = gateway.issue

        def lost(*args):
            secret = create(*args)
            raise TimeoutError(secret)

        with patch.object(gateway, "issue", lost):
            response = self.client.post("/api/keys", json=self.operation(days=7))
        self.assertEqual(response.status_code, 503)
        self.assertNotIn("demo-", response.text)
        self.assertEqual(
            self.client.post("/api/keys", json=self.operation(days=7)).status_code, 409
        )
        pending = self.client.get("/api/keys").json()[0]
        self.assertEqual(pending["state"], "uncertain")
        result = self.client.post(
            f"/api/keys/{pending['alias']}/reconcile", json=self.operation()
        )
        self.assertEqual(result.status_code, 200)
        with self.store.transaction() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM issued").fetchone()[0], 0)
        self.issue()

    def test_uncertain_revocation_and_restart(self):
        self.login()
        alias = self.issue()["alias"]
        gateway = self.app.state.gateway
        original = gateway.revoke

        def lost(*args):
            original(*args)
            raise TimeoutError

        with patch.object(gateway, "revoke", lost):
            result = self.client.post(f"/api/keys/{alias}/rotate", json=self.operation(days=7))
        self.assertEqual(result.status_code, 503)
        self.assertEqual(self.client.post("/api/keys", json=self.operation(days=7)).status_code, 409)
        self.assertEqual(self.client.post(f"/api/keys/{alias}/reconcile", json=self.operation()).status_code, 200)
        alias = self.issue()["alias"]
        with self.store.transaction() as db:
            db.execute("UPDATE keys SET state='creating' WHERE alias=?", (alias,))
        recover_after_restart(self.store)
        self.assertEqual(self.client.get("/api/keys").json()[0]["state"], "uncertain")
        self.assertEqual(self.client.post(f"/api/keys/{alias}/reconcile", json=self.operation()).status_code, 200)
        self.issue()

    def test_unexpected_api_identity(self):
        self.login()
        gateway = self.app.state.gateway
        with patch.object(gateway, "request", return_value={"key": secrets.token_urlsafe(), "user_id": "wrong"}):
            self.assertEqual(self.client.post("/api/keys", json=self.operation(days=7)).status_code, 503)
        self.assertEqual(self.client.get("/api/keys").json()[0]["state"], "uncertain")

    def test_rotation_failure_after_revoke(self):
        self.login()
        alias = self.issue()["alias"]
        with patch.object(self.app.state.gateway, "issue", side_effect=Unavailable):
            response = self.client.post(
                f"/api/keys/{alias}/rotate", json=self.operation(days=7)
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            [k["state"] for k in self.client.get("/api/keys").json()],
            ["failed", "revoked"],
        )
        self.issue()

    def test_gateway_down_and_expiry(self):
        self.login()
        gateway = self.app.state.gateway
        gateway.online = False
        self.assertEqual(
            self.client.post("/api/keys", json=self.operation(days=7)).status_code, 503
        )
        gateway.online = True
        key = self.issue()
        with self.store.transaction() as db:
            db.execute("UPDATE keys SET expires=0 WHERE alias=?", (key["alias"],))
            db.execute("UPDATE issued SET expires=0 WHERE alias=?", (key["alias"],))
        self.assertEqual(self.client.get("/api/keys").json()[0]["state"], "expired")
        self.issue()

    def test_catalog_rights_and_sources(self):
        self.login("nora")
        models = self.client.get("/api/models").json()
        self.assertEqual([m["alias"] for m in models], ["local-qwen-1.7b"])
        self.assertEqual(models[0]["benchmark"]["tokens"], 15.749)
        self.assertEqual(models[0]["benchmark"]["samples"], 12)
        self.app.state.gateway.online = False
        self.assertFalse(self.client.get("/api/models").json()[0]["available"])

    def test_cookie_and_logout(self):
        response = self.login()
        self.assertIn("HttpOnly", response.headers["set-cookie"])
        self.assertIn("SameSite=strict", response.headers["set-cookie"])
        self.assertEqual(response.headers["cache-control"], "no-store")
        self.assertNotIn(self.passwords["camille"], response.text)
        self.assertEqual(self.client.post("/api/logout", json={}).status_code, 200)
        self.assertEqual(self.client.get("/api/session").status_code, 401)

    def test_cross_origin_and_csrf(self):
        self.login()
        for header in (
            {"Origin": "https://example.org"},
            {"X-CSRF-Token": "invalid"},
            {"Host": "example.org"},
        ):
            self.assertEqual(
                self.client.post("/api/logout", headers=header, json={}).status_code,
                403,
            )

    def test_invalid_input_and_rate_limit(self):
        secret = secrets.token_urlsafe()
        result = self.client.post("/api/login", json={"password": secret})
        self.assertEqual(result.status_code, 422)
        self.assertNotIn(secret, result.text)
        for _ in range(10):
            response = self.client.post(
                "/api/login", json={"login": "nora", "password": secret}
            )
            self.assertEqual(response.status_code, 401)
        self.assertEqual(
            self.client.post(
                "/api/login", json={"login": "nora", "password": secret}
            ).status_code,
            429,
        )

    def test_expired_session(self):
        self.login()
        with self.store.transaction() as db:
            db.execute("UPDATE sessions SET expires=0")
        self.assertEqual(self.client.get("/api/session").status_code, 401)
