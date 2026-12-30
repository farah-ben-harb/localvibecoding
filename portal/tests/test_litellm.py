"""Contrats HTTP sur transport mémoire. Aucun socket ni service LiteLLM."""

import json
import logging
import secrets
import ssl
import time
import unittest
from datetime import UTC, datetime
from unittest.mock import patch

import httpx

from portal.gateway import Uncertain
from portal.litellm import ADMIN_ORIGIN, ROLE, LiteLLMClient, identity
from portal.store import MODELS, digest


class Proxy:
    def __init__(self):
        self.users = {}
        self.keys = {}
        self.calls = []
        self.failure = None
        self.secret = None
        self.activity = {}
        self.clock = time.time

    def handle(self, request):
        path = request.url.path
        data = (
            dict(request.url.params)
            if request.method == "GET"
            else json.loads(request.content)
        )
        self.calls.append((request.method, path, data))
        if self.failure:
            failure = self.failure(request)
            if failure is not None:
                return failure
        return self.respond(path, data)

    def respond(self, path, data):
        uid = data.get("user_id")
        if path == "/v2/user/info":
            return (
                httpx.Response(200, json=self.users[uid])
                if uid in self.users
                else httpx.Response(404)
            )
        if path == "/user/new":
            self.users[uid] = {**data, "teams": []}
            return httpx.Response(200, json={"user_id": uid, "key": ""})
        if path == "/user/update":
            self.users[uid].update(data)
            return httpx.Response(200, json={"user_id": uid, "data": self.users[uid]})
        if path == "/key/list":
            rows = [
                key
                for key in self.keys.values()
                if key.get("user_id") == uid
                or key.get("key_alias") == data.get("key_alias")
            ]
            return httpx.Response(
                200,
                json={
                    "keys": rows,
                    "total_count": len(rows),
                    "current_page": 1,
                    "total_pages": int(bool(rows)),
                },
            )
        if path == "/key/generate":
            self.secret = "sk-" + secrets.token_urlsafe(24)
            expiry = int(self.clock()) + int(data["duration"][:-1])
            row = {
                **data,
                "expires": datetime.fromtimestamp(expiry, UTC).isoformat(),
                "token": digest(self.secret),
                "blocked": False,
                "allowed_routes": ["llm_api_routes"],
            }
            self.keys[data["key_alias"]] = row
            return httpx.Response(
                200, json={**row, "key": self.secret, "token_id": row["token"]}
            )
        if path == "/key/delete":
            for alias in data["key_aliases"]:
                self.keys.pop(alias, None)
            return httpx.Response(200, json={"deleted_keys": data["key_aliases"]})
        if path == "/user/daily/activity":
            if uid not in self.activity:
                return httpx.Response(503)
            pages = self.activity[uid]
            return httpx.Response(200, json=pages[int(data["page"]) - 1])
        raise AssertionError("Route inattendue")


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.proxy = Proxy()
        self.credential = secrets.token_urlsafe(32)
        self.client = LiteLLMClient(
            self.credential, transport=httpx.MockTransport(self.proxy.handle)
        )
        self.user = {
            "id": secrets.token_hex(16),
            "role": "student",
            "enabled": 1,
            "models": list(MODELS),
            "rpm": 4,
            "tpm": 1200,
        }
        self.owner = self.user["id"]
        self.uid = identity(self.owner)
        self.alias = "portal-" + secrets.token_hex(16)

    def test_tls_and_route_allowlist(self):
        self.assertTrue(self.client._tls.check_hostname)
        self.assertEqual(self.client._tls.verify_mode, ssl.CERT_REQUIRED)
        for method, path in (
            ("GET", "/key/generate"),
            ("POST", "/v1/messages"),
            ("POST", "/v1/chat/completions"),
            ("GET", "/v1/models"),
            ("GET", "/key/list?user_id=other"),
            ("GET", "https://example.invalid"),
        ):
            with self.assertRaises(Uncertain):
                self.client._request(method, path, {})
        self.assertFalse(self.proxy.calls)
        with self.assertRaises(ValueError):
            LiteLLMClient(self.credential, transport=httpx.HTTPTransport())

    def test_identity_readback_and_quota_update(self):
        def validate(request):
            self.assertEqual(
                str(request.url.copy_with(path="", query=None)).rstrip("/"),
                ADMIN_ORIGIN,
            )
            self.assertTrue(
                request.headers["authorization"] == "Bearer " + self.credential
            )

        self.proxy.failure = validate
        self.client.sync_identity(self.user, provision=True)
        self.client.sync_identity(self.user)
        self.user["rpm"] = 2
        self.client.sync_identity(self.user)
        writes = [c for c in self.proxy.calls if c[0] == "POST"]
        self.assertEqual([c[1] for c in writes], ["/user/new", "/user/update"])
        self.assertFalse(writes[0][2]["auto_create_key"])
        self.assertFalse(writes[0][2]["send_invite_email"])
        self.assertEqual(writes[0][2]["user_role"], ROLE)
        self.assertEqual(writes[1][2]["rpm_limit"], 2)
        self.assertEqual(writes[1][2]["user_id"], self.uid)
        self.assertNotIn("user_role", writes[1][2])
        self.assertNotIn("password", str(self.proxy.calls))
        self.assertNotIn(self.credential, str(self.proxy.calls))

    def test_identity_refuses_missing_or_foreign(self):
        with self.assertRaises(Uncertain):
            self.client.sync_identity(self.user)
        self.client.sync_identity(self.user, provision=True)
        self.proxy.users[self.uid]["user_role"] = "proxy_admin"
        with self.assertRaises(Uncertain):
            self.client.sync_identity(self.user)
        with self.assertRaises(Uncertain):
            self.client.sync_identity({**self.user, "models": []})
        self.assertEqual(sum(c[0] == "POST" for c in self.proxy.calls), 1)

    def test_incomplete_user_is_not_updated(self):
        self.client.sync_identity(self.user, provision=True)
        for field in ("models", "rpm_limit", "tpm_limit"):
            value = self.proxy.users[self.uid].pop(field)
            with self.assertRaises(Uncertain):
                self.client.sync_identity(self.user)
            self.proxy.users[self.uid][field] = value
        self.assertFalse(any(c[1] == "/user/update" for c in self.proxy.calls))

    def test_create_and_verify_revoke(self):
        secret, expires = self.client.issue(
            self.user, self.alias, int(time.time()) + 600
        )
        self.assertTrue(secret == self.proxy.secret)
        self.assertGreater(expires, time.time())
        self.assertEqual(self.client.models(self.owner, self.alias), list(MODELS))
        with self.assertRaises(Uncertain):
            self.client.issue(
                self.user, "portal-" + secrets.token_hex(16), int(time.time()) + 600
            )
        self.client.revoke(self.owner, self.alias)
        self.assertFalse(self.proxy.keys)
        self.assertEqual(self.proxy.calls[-1][1], "/key/list")
        params = next(c[2] for c in self.proxy.calls if c[1] == "/key/generate")
        self.assertEqual(params["user_id"], self.uid)
        self.assertEqual(params["key_type"], "llm_api")
        self.assertEqual(params["max_parallel_requests"], 1)
        self.assertEqual(params["tpm_limit"], 1200)
        self.assertEqual(params["rpm_limit"], 4)

    def test_duration_accounts_for_request_transit(self):
        # Le proxy calcule l'expiration à réception, après le passage à la seconde suivante.
        now = 1800000000
        self.proxy.clock = lambda: now + 1.1
        with patch("portal.litellm.time") as clock:
            clock.time.side_effect = [now + 0.9, now + 1.2]
            _, expires = self.client.issue(self.user, self.alias, now + 900)
        self.assertLessEqual(expires, now + 900)
        request = next(c[2] for c in self.proxy.calls if c[1] == "/key/generate")
        self.assertEqual(request["duration"], "898s")

    def test_foreign_or_duplicate_keys_never_deleted(self):
        self.client.issue(self.user, self.alias, int(time.time()) + 600)
        with self.assertRaises(Uncertain):
            self.client.revoke(secrets.token_hex(16), self.alias)
        self.proxy.keys["duplicate"] = self.proxy.keys[self.alias].copy()
        with self.assertRaises(Uncertain):
            self.client.revoke(self.owner, self.alias)
        self.assertFalse(any(c[1] == "/key/delete" for c in self.proxy.calls))

    def test_revoke_echo_without_removal_is_uncertain(self):
        self.client.issue(self.user, self.alias, int(time.time()) + 600)
        self.proxy.failure = lambda req: (
            httpx.Response(200, json={"deleted_keys": [self.alias]})
            if req.url.path == "/key/delete"
            else None
        )
        with self.assertRaises(Uncertain):
            self.client.revoke(self.owner, self.alias)

    def test_bad_status_and_response_do_not_leak_or_retry(self):
        for status in (401, 403, 429, 500, 307):
            with self.subTest(status=status):
                self.proxy.failure = lambda req, code=status: httpx.Response(
                    code,
                    json={"detail": self.credential},
                    headers={"location": "https://example.invalid"},
                )
                before = len(self.proxy.calls)
                with (
                    self.assertLogs("httpx", level=logging.INFO) as logs,
                    self.assertRaises(Uncertain) as err,
                ):
                    self.client.sync_identity(self.user, provision=True)
                self.assertEqual(len(self.proxy.calls), before + 1)
                self.assertNotIn(self.credential, str(err.exception) + str(logs.output))
        for content in (b"[]", b"invalid", b'{"a":1,"a":2}', b"x" * 2100000):
            self.proxy.failure = lambda req, body=content: httpx.Response(
                200, content=body, headers={"content-type": "application/json"}
            )
            with self.assertRaises(Uncertain):
                self.client.lookup(self.owner, self.alias)

    def test_transport_timeout_and_network_failure(self):
        for error in (httpx.ReadTimeout, httpx.ConnectError):
            with patch.object(
                self.proxy, "failure", side_effect=error(self.credential)
            ):
                with self.assertRaises(Uncertain) as exc:
                    self.client.sync_identity(self.user)
                self.assertNotIn(self.credential, str(exc.exception))

    def test_invalid_key_response(self):
        for invalid in (
            {"key": self.credential},
            {"user_id": "other"},
            {"expires": "bad"},
            {"rpm_limit": 0},
            {"models": []},
            {"token_id": "wrong"},
        ):
            self.proxy.keys.clear()
            self.proxy.failure = None
            self.client.issue(self.user, self.alias, int(time.time()) + 600)
            row = self.proxy.keys.pop(self.alias)
            response = {
                **row,
                "key": self.proxy.secret,
                "token_id": row["token"],
                **invalid,
            }
            self.proxy.failure = lambda req, result=response: (
                httpx.Response(200, json=result)
                if req.url.path == "/key/generate"
                else None
            )
            with self.assertRaises(Uncertain):
                self.client.issue(self.user, self.alias, int(time.time()) + 600)
