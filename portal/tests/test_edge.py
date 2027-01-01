import re
import unittest

from portal.edge import AGENT_ROUTES, PORTAL_ROUTES, render, routes, validate_hosts
from portal.litellm import LiteLLMClient


class EdgeTests(unittest.TestCase):
    def test_dynamic_routes(self):
        patterns = re.findall(r'"~([^"]+)" 1;', routes("portal", PORTAL_ROUTES))
        for action in ("rotate", "revoke", "reconcile"):
            uri = "POST:/api/keys/portal-" + "a" * 32 + "/" + action
            self.assertTrue(any(re.fullmatch(pattern, uri) for pattern in patterns))
            self.assertFalse(
                any(re.fullmatch(pattern, uri + "/") for pattern in patterns)
            )

    def test_oidc_callback_is_bounded_to_code_and_state(self):
        patterns = re.findall(r'"~([^"]+)" 1;', routes("portal", PORTAL_ROUTES))
        path = "GET:/api/oidc/callback?code=example&state=state"
        self.assertTrue(any(re.fullmatch(pattern, path) for pattern in patterns))
        self.assertFalse(
            any(re.fullmatch(pattern, path + "&url=untrusted") for pattern in patterns)
        )

    def test_strict_origins(self):
        names = ("portal.example.test", "agents.example.test")
        client = LiteLLMClient("a" * 24, public_hosts=names)
        self.assertEqual(client.agent_origin, "https://agents.example.test")
        for value in (
            names[0],
            "localhost",
            "http://host",
            "host.test;\n",
            "x.test#foo",
            "a..b",
            "127.0.0.1",
        ):
            with self.assertRaises(ValueError):
                validate_hosts(names[0], value)

    def test_edge_contract(self):
        self.assertEqual(
            AGENT_ROUTES,
            {
                "GET": ("/v1/models",),
                "POST": (
                    "/v1/messages",
                    "/v1/messages?beta=true",
                    "/v1/chat/completions",
                ),
            },
        )
        with self.assertRaises(ValueError):
            render("/tmp/edge", bind="0.0.0.0")
        with self.assertRaises(ValueError):
            render("/tmp/edge", management="0.0.0.0/0")
