import secrets
import shutil
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from portal.app import ORIGIN, create_app
from portal.bootstrap import DEMO, seed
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
        response = client.post("/api/login", json={"login": name, "password": self.passwords[name]})
        self.assertEqual(response.status_code, 200)
        client.headers["X-CSRF-Token"] = response.json()["csrf"]
        return response

    def test_local_mode(self):
        self.assertEqual(self.client.get("/health").json(), {"mode": "simulation"})
        self.assertEqual(self.client.get("/api/session").status_code, 401)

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
        for header in ({"Origin": "https://example.org"}, {"X-CSRF-Token": "invalid"}, {"Host": "example.org"}):
            self.assertEqual(self.client.post("/api/logout", headers=header, json={}).status_code, 403)

    def test_invalid_input_and_rate_limit(self):
        secret = secrets.token_urlsafe()
        result = self.client.post("/api/login", json={"password": secret})
        self.assertEqual(result.status_code, 422)
        self.assertNotIn(secret, result.text)
        for _ in range(10):
            response = self.client.post("/api/login", json={"login": "nora", "password": secret})
            self.assertEqual(response.status_code, 401)
        self.assertEqual(self.client.post("/api/login", json={"login": "nora", "password": secret}).status_code, 429)

    def test_expired_session(self):
        self.login()
        with self.store.transaction() as db:
            db.execute("UPDATE sessions SET expires=0")
        self.assertEqual(self.client.get("/api/session").status_code, 401)
