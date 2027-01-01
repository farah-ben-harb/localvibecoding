"""Fournisseur éphémère, échange de code et clés de signature en mémoire."""

import secrets
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import httpx
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

from portal.app import create_app
from portal.oidc import Provider, bind, challenge
from portal.store import MODELS, Store, add_user

HOST = "https://portail.lab.test"
ISSUER = "https://idp.lab.test"
CLIENT = "portal-test"


class TestProvider:
    def __init__(self):
        self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public = jwt.algorithms.RSAAlgorithm.to_jwk(
            self.private.public_key(), as_dict=True
        )
        self.public.update(kid="test", use="sig", alg="RS256")
        self.overrides = {}
        self.codes = {}
        self.bad_signature = False
        self.secret = secrets.token_urlsafe(32)

    def authorize(self, location, subject):
        url = urlsplit(location)
        assert url.path == "/authorize" and url.netloc == "idp.lab.test"
        params = {name: values[0] for name, values in parse_qs(url.query).items()}
        assert params["scope"] == "openid" and params["response_type"] == "code"
        assert params["code_challenge_method"] == "S256"
        assert params["redirect_uri"] == HOST + "/api/oidc/callback"
        code = secrets.token_urlsafe(32)
        self.codes[code] = (params, subject)
        return {"code": code, "state": params["state"]}

    def handle(self, request):
        if request.url.path == "/jwks":
            return httpx.Response(200, json={"keys": [self.public]})
        assert request.url.path == "/token" and request.method == "POST"
        assert request.headers.get("authorization", "").startswith("Basic ")
        data = parse_qs(request.content.decode())
        params, sub = self.codes.pop(data["code"][0])
        if (
            challenge(data["code_verifier"][0]) != params["code_challenge"]
            or data["redirect_uri"][0] != params["redirect_uri"]
            or data["grant_type"][0] != "authorization_code"
        ):
            return httpx.Response(400)
        now = int(time.time())
        claims = {
            "sub": sub,
            "iss": ISSUER,
            "aud": CLIENT,
            "iat": now,
            "exp": now + 600,
            "nonce": params["nonce"],
            "role": "admin",
            **self.overrides,
        }
        signer = (
            rsa.generate_private_key(public_exponent=65537, key_size=2048)
            if self.bad_signature
            else self.private
        )
        return httpx.Response(
            200,
            json={
                "id_token": jwt.encode(
                    claims, signer, algorithm="RS256", headers={"kid": "test"}
                )
            },
        )


class OIDCTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Store(Path(directory.name) / "iam.db")
        self.idp = TestProvider()
        self.provider = Provider(
            ISSUER,
            CLIENT,
            self.idp.secret,
            transport=httpx.MockTransport(self.idp.handle),
        )
        self.app = create_app(self.store, origin=HOST, oidc=self.provider)
        with self.store.transaction() as db:
            for name, role in (
                ("admin", "admin"),
                ("alice", "student"),
                ("bob", "student"),
            ):
                uid = add_user(
                    db,
                    name,
                    name,
                    role,
                    secrets.token_urlsafe(32),
                    MODELS[:1] if role == "student" else (),
                )
                bind(db, self.provider, name, uid)
                if name == "alice":
                    self.owner = uid

    def browser(self):
        client = TestClient(
            self.app, base_url=HOST, headers={"origin": HOST}, follow_redirects=False
        )
        self.addCleanup(client.close)
        return client

    def flow(self, client, name="alice"):
        result = client.get("/api/oidc/start")
        self.assertEqual(result.status_code, 303)
        self.assertNotIn(self.idp.secret, result.headers["location"])
        return self.idp.authorize(result.headers["location"], name)

    def login(self, name):
        client = self.browser()
        data = self.flow(client, name)
        result = client.get(
            "/api/oidc/callback", params=data, headers={"sec-fetch-site": "cross-site"}
        )
        self.assertEqual(result.status_code, 303)
        self.assertIn("Secure", result.headers["set-cookie"])
        self.assertEqual(client.get("/api/oidc/callback", params=data).status_code, 403)
        session = client.get("/api/session").json()
        client.headers["x-csrf-token"] = session["csrf"]
        return client, session["user"]

    def test_provider_rejects_an_untrusted_destination(self):
        for issuer in (
            "http://idp.lab.test",
            "https://idp.lab.test?other",
            "https://idp.lab.test#frag",
        ):
            with self.assertRaises(ValueError):
                Provider(issuer, CLIENT, self.idp.secret)
        with self.assertRaises(ValueError):
            Provider(ISSUER, CLIENT, self.idp.secret, token_path="//other.test")
        with self.assertRaises(ValueError):
            Provider(ISSUER, CLIENT, self.idp.secret, ca=False)

    def test_roles_and_stable_identity(self):
        alice, user = self.login("alice")
        self.assertEqual((user["role"], user["id"]), ("student", self.owner))
        self.assertEqual(alice.get("/api/admin/audit").status_code, 403)
        self.assertEqual(self.login("alice")[1]["id"], self.owner)
        self.assertEqual(self.login("admin")[1]["role"], "admin")
        self.assertEqual(
            alice.post(
                "/api/login", json={"login": "alice", "password": "x"}
            ).status_code,
            403,
        )
        self.assertEqual(
            alice.post(
                "/api/logout", json={}, headers={"x-csrf-token": ""}
            ).status_code,
            403,
        )
        self.assertEqual(alice.post("/api/logout", json={}).status_code, 200)
        self.assertEqual(alice.get("/api/session").status_code, 401)

    def test_flow_and_claim_validation(self):
        client = self.browser()
        data = self.flow(client)
        self.assertEqual(
            self.browser().get("/api/oidc/callback", params=data).status_code, 403
        )
        self.assertEqual(
            client.get(
                "/api/oidc/callback", params={**data, "state": "x" * 43}
            ).status_code,
            403,
        )
        for claims in (
            {"iss": "https://other.invalid"},
            {"aud": "wrong"},
            {"nonce": "wrong"},
            {"exp": 1},
            {"iat": int(time.time()) + 600},
            {"azp": "other"},
        ):
            self.idp.overrides = claims
            self.assertEqual(
                client.get("/api/oidc/callback", params=self.flow(client)).status_code,
                401,
            )
        self.idp.overrides = {}
        self.idp.bad_signature = True
        self.assertEqual(
            client.get("/api/oidc/callback", params=self.flow(client)).status_code, 401
        )
        self.idp.bad_signature = False
        self.assertEqual(
            client.get(
                "/api/oidc/callback", params=self.flow(client, "unknown")
            ).status_code,
            403,
        )
        self.assertEqual(client.get("/api/session").status_code, 401)

    def test_disable_revokes_key_and_session(self):
        client, _ = self.login("alice")
        admin, _ = self.login("admin")
        response = client.post("/api/keys", json={"id": uuid4().hex, "days": 1})
        self.assertEqual(response.status_code, 200)
        key = response.json()
        path = "/api/admin/users/" + self.owner + "/disable"
        self.assertEqual(client.post(path, json={"id": uuid4().hex}).status_code, 403)
        self.assertEqual(admin.post(path, json={"id": uuid4().hex}).status_code, 200)
        self.assertIsNone(self.app.state.gateway.lookup(self.owner, key["alias"]))
        self.assertEqual(client.get("/api/session").status_code, 401)
        self.assertEqual(
            client.get("/api/oidc/callback", params=self.flow(client)).status_code, 403
        )
