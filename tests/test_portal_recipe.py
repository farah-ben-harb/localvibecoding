"""Tests sans socket des frontières de la recette Windows."""

import secrets
import unittest
from unittest.mock import patch

from starlette.testclient import TestClient

from scripts.portal_recipe.channels import Channels
from scripts.portal_recipe.cluster import MINIMUM, Abort, Guard
from scripts.portal_recipe.proxy import permitted


class RecipeBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.channel = Channels(None, *(secrets.token_urlsafe(24) for _ in range(3)))

    def test_administration_denies_untrusted_requests(self):
        client = TestClient(self.channel.admin)
        self.addCleanup(client.close)
        self.assertEqual(client.get("/v2/user/info").status_code, 403)
        client.headers["authorization"] = "Bearer " + self.channel.service
        self.assertEqual(client.get("/v1/models").status_code, 403)
        self.assertEqual(client.get("/key/list").status_code, 400)
        self.assertEqual(
            client.post("/user/new", json={"user_role": "proxy_admin"}).status_code,
            400,
        )
        self.assertFalse(self.channel.events)

    def test_agents_deny_management_and_service_credentials(self):
        client = TestClient(self.channel.agents)
        self.addCleanup(client.close)
        for token in self.channel.secrets:
            client.headers["authorization"] = "Bearer " + token
            self.assertEqual(client.get("/key/list").status_code, 403)
            self.assertEqual(client.get("/v1/models").status_code, 403)
        self.assertFalse(self.channel.events)

    def test_private_proxy_filters_methods_and_paths(self):
        proof = secrets.token_bytes(32)
        scope = {
            "type": "http",
            "client": ("127.0.0.1", 1),
            "method": "GET",
            "path": "/v1/models",
            "headers": [(b"x-trial-channel", proof)],
        }
        self.assertTrue(permitted(scope, proof))
        for changes in (
            {"path": "/v1/messages", "method": "POST"},
            {"path": "/v1/chat/completions", "method": "POST"},
            {"path": "/key/update", "method": "POST"},
            {"headers": []},
            {"client": ("192.0.2.1", 1)},
        ):
            self.assertFalse(permitted({**scope, **changes}, proof))

    def test_memory_threshold_latches(self):
        with patch("scripts.portal_recipe.cluster.psutil.virtual_memory") as memory:
            memory.return_value.available = MINIMUM
            guard = Guard()
            self.addCleanup(guard.close)
            memory.return_value.available = MINIMUM - 1
            with self.assertRaises(Abort):
                guard.check()
            memory.return_value.available = MINIMUM + 1
            with self.assertRaises(Abort):
                guard.check()
