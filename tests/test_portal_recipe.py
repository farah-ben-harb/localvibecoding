"""Tests sans socket des frontières de la recette Windows."""

import os
import secrets
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from threading import Event
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from starlette.responses import Response
from starlette.testclient import TestClient

from scripts.portal_recipe.channels import Channels
from scripts.portal_recipe.cluster import MINIMUM, Abort, Guard
from scripts.portal_recipe.coordination import configuration
from scripts.portal_recipe.e2e import correct_code, correct_sum, preflight
from scripts.portal_recipe.fixture import CHAT, MESSAGES, RESPONSES, Fixture, prompt
from scripts.portal_recipe.linux import agent_route
from scripts.portal_recipe.provision import MODEL_BYTES, layers
from scripts.portal_recipe.quotas import call, totals_match
from scripts.portal_recipe.report import publish
from scripts.portal_runtime import (
    MODEL,
    PROFILE,
    AgentEntrance,
    check_profile,
    permitted,
    probe,
    protected_worker,
)


class RecipeBoundaryTests(unittest.TestCase):
    def setUp(self):
        guard = SimpleNamespace(low=Event())
        self.channel = Channels(guard, *(secrets.token_urlsafe(24) for _ in range(3)))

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

    def test_explicit_quota_mode_limits_requests_and_provider(self):
        guard = self.channel.guard
        token = secrets.token_urlsafe(24)
        self.channel.issued.append(token)
        agent = TestClient(self.channel.agents)
        self.addCleanup(agent.close)
        agent.headers["authorization"] = "Bearer " + token
        body = prompt("local-qwen-1.7b")
        self.assertEqual(agent.post(CHAT, json=body).status_code, 403)
        credential = secrets.token_urlsafe(24)
        self.channel.fixture = Fixture(credential, guard)
        for path in (CHAT, MESSAGES):
            self.assertEqual(
                agent.post(path, json={**body, "stream": True}).status_code, 403
            )
            self.assertEqual(
                agent.post(path, json={**body, "model": "external"}).status_code, 403
            )

            async def reply(scope, receive, send, auth, fields):
                await Response(status_code=200)(scope, receive, send)

            with patch.object(self.channel, "forward", side_effect=reply) as forward:
                agent.post(path, json=body)
                forward.assert_awaited_once()
        provider = TestClient(self.channel.provider)
        self.addCleanup(provider.close)
        data = prompt("fixture-small")
        self.assertEqual(provider.post(CHAT, json=data).status_code, 403)
        provider.headers["authorization"] = "Bearer " + credential
        result = provider.post(CHAT, json=data)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["usage"]["total_tokens"], 32)
        self.assertEqual(self.channel.fixture.calls, [None, "fixture-small"])
        result = provider.post(
            RESPONSES, json={"model": "fixture-small", "input": "fixture"}
        )
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["usage"]["total_tokens"], 32)
        self.assertEqual(agent.post(RESPONSES, json=body).status_code, 403)

    def test_inference_requires_explicit_proxy_mode_and_proof(self):
        proof = secrets.token_bytes(32)
        scope = {
            "type": "http",
            "client": ("127.0.0.1", 1),
            "method": "POST",
            "headers": [(b"x-trial-channel", proof)],
        }
        for path in (CHAT, MESSAGES):
            self.assertTrue(permitted({**scope, "path": path}, proof, quotas=True))
            self.assertFalse(
                permitted({**scope, "path": path, "headers": []}, proof, quotas=True)
            )
        self.assertFalse(
            permitted({**scope, "path": "/v1/responses"}, proof, quotas=True)
        )

    def test_rejected_request_must_not_reach_provider(self):
        self.channel.fixture = Fixture(secrets.token_urlsafe(24), self.channel.guard)
        trial = SimpleNamespace(
            guard=SimpleNamespace(check=lambda: None),
            channels=self.channel,
            coordination=None,
            record=lambda *_: None,
        )
        key = {"secret": secrets.token_urlsafe(24)}
        model = "local-qwen-1.7b"
        response = SimpleNamespace(status_code=429, content=b"")
        client = SimpleNamespace(post=lambda *args, **kwargs: response)
        self.assertEqual(call(trial, client, key, "Refus", CHAT, model, (429,)), 429)

        def transmitted(*args, **kwargs):
            self.channel.fixture.calls.append("fixture-small")
            return response

        client.post = transmitted
        with self.assertRaises(Abort):
            call(trial, client, key, "Refus", CHAT, model, (429,))

    def test_statistics_detect_wrong_model_or_token_total(self):
        model = "local-qwen-1.7b"
        counts = Counter({model: 2})
        row = {"model": model, "requests": 3, "errors": 1, "input": 16, "output": 48}
        self.assertTrue(totals_match([row], counts))
        self.assertFalse(totals_match([{**row, "output": 47}], counts))
        self.assertFalse(totals_match([{**row, "model": "local-qwen-4b"}], counts))

    def test_ci_report_excludes_secrets_and_raw_responses(self):
        value = secrets.token_urlsafe(24)
        result = {
            "status": "échec",
            "phase": "statistiques",
            "initial_mib": 12000,
            "minimum_mib": 9000,
            "steps": [["Clés résiduelles", 0]],
        }
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.dict(
                os.environ, RUNNER_TEMP=folder, GITHUB_SHA="0" * 40, GITHUB_RUN_ID="1"
            ),
        ):
            with self.assertRaises(Abort):
                publish({**result, "steps": [["Erreur", value]]}, [value])
            self.assertFalse(any((Path(folder) / "portal-report").iterdir()))
            (Path(folder) / "portal-report").rmdir()
            publish(result, [value])
            self.assertEqual(
                {p.name for p in (Path(folder) / "portal-report").iterdir()},
                {"trace.json", "report.md"},
            )

    def test_redis_requires_tls_and_durable_counters(self):
        config = configuration(Path("isolated"), "0" * 64)
        for setting in (
            "bind 127.0.0.1",
            "protected-mode yes",
            "port 0",
            "tls-port 46379",
            "appendonly yes",
            "appendfsync always",
            "aof-load-truncated no",
            "maxmemory-policy noeviction",
            "user default off resetpass ~* +@write +@transaction -@dangerous",
        ):
            self.assertIn(setting, config.splitlines())
        self.assertNotIn("+@all", config)

    def test_runtime_requires_verified_coordination(self):
        profile = check_profile(PROFILE)
        self.assertEqual(profile["model_list"][0]["model_name"], MODEL)
        proof = secrets.token_bytes(32)
        scope = {
            "type": "http",
            "method": "POST",
            "path": CHAT,
            "client": ("127.0.0.1", 1),
            "headers": [(b"x-trial-channel", proof)],
        }

        async def app(scope, receive, send):
            self.assertNotIn((b"x-trial-channel", proof), scope["headers"])
            await Response(status_code=200)(scope, receive, send)

        with patch(
            "scripts.portal_runtime.probe", side_effect=[False, True, False, True]
        ):
            with self.assertRaises(RuntimeError):
                protected_worker(
                    app, proof, quotas=True, coordination=object(), marker="test"
                )
            worker = protected_worker(
                app, proof, quotas=True, coordination=object(), marker="test"
            )

            async def invoke():
                async def send(message):
                    if message["type"] == "http.response.start":
                        status.append(message["status"])

                status = []
                await worker(scope, None, send)
                await worker(scope, None, send)
                return status

            import asyncio

            self.assertEqual(asyncio.run(invoke()), [503, 200])

    def test_agent_entrance_limits_forwarding(self):
        proof = secrets.token_urlsafe(32)
        key = "sk-" + secrets.token_hex(32)
        calls = []

        def upstream(request):
            self.assertEqual(request.url.host, "127.0.0.1")
            self.assertEqual(request.url.port, 4101)
            self.assertEqual(request.headers["x-trial-channel"], proof)
            self.assertEqual(request.headers["authorization"], "Bearer " + key)
            calls.append(request.url.path)
            return httpx.Response(429, text=key)

        entrance = AgentEntrance(proof, blocked=(proof,))
        client = TestClient(
            entrance,
            client=("127.0.0.1", 1),
            headers={"authorization": "Bearer " + key},
        )
        with patch(
            "httpx.AsyncHTTPTransport.handle_async_request", side_effect=upstream
        ):
            self.assertEqual(client.get("/key/list").status_code, 403)
            self.assertEqual(
                client.post(CHAT, json=prompt("local-qwen-4b")).status_code, 400
            )
            self.assertEqual(
                client.post(
                    CHAT, json={**prompt(MODEL), "api_base": "invalid"}
                ).status_code,
                400,
            )
            for path in (MESSAGES, CHAT):
                response = client.post(path, json=prompt(MODEL))
                self.assertEqual((response.status_code, response.content), (429, b""))
            self.assertEqual(
                client.post(MESSAGES + "?beta=true", json=prompt(MODEL)).status_code,
                429,
            )
            for path in (
                MESSAGES + "?beta=true&other=1",
                MESSAGES + "?beta=false",
                CHAT + "?beta=true",
            ):
                self.assertEqual(client.post(path, json=prompt(MODEL)).status_code, 403)
            self.assertEqual(calls, [MESSAGES, CHAT, MESSAGES])

    def test_admission_fails_when_coordination_cannot_be_verified(self):
        marker = secrets.token_urlsafe(24)
        client = SimpleNamespace(
            info=lambda _: {"run_id": "current"},
            get=lambda key: (
                marker.encode() if key == "trial:coordination" else b"current"
            ),
        )
        self.assertTrue(probe(client, marker))
        client.info = lambda _: {"run_id": "restarted"}
        self.assertFalse(probe(client, marker))
        client.get = lambda _: None
        self.assertFalse(probe(client, marker))
        with patch("scripts.portal_runtime.redis.Redis.info", side_effect=OSError):
            from scripts.portal_runtime import connection

            with connection("unused", marker) as client:
                self.assertFalse(probe(client, marker))

    def test_local_preflight_blocks_insufficient_headroom(self):
        memory = SimpleNamespace(available=MINIMUM + 1024**3, total=24 * 1024**3)
        with (
            patch(
                "scripts.portal_recipe.e2e.psutil.virtual_memory", return_value=memory
            ),
            patch("scripts.portal_recipe.linux.check_isolation"),
            patch("scripts.portal_recipe.e2e.inventory", return_value=(1359293444, 0)),
            patch("scripts.portal_recipe.e2e.listeners", return_value=[]),
            patch(
                "scripts.portal_recipe.e2e.executables",
                return_value={"redis": Path("missing")},
            ),
        ):
            report = preflight()
        self.assertIn("mémoire", report["blockers"])
        self.assertIn("redis", report["blockers"])
        self.assertEqual(report["floor_mib"], 4096)
        self.assertEqual(report["required_mib"], 7441)

    def test_registry_rejects_multiple_models_and_size_drift(self):
        manifest = {
            "config": {"mediaType": "config", "size": 487},
            "layers": [
                {"mediaType": "application/vnd.ollama.image.model", "size": 1359279776},
                {"mediaType": "template", "size": 1723},
                {"mediaType": "license", "size": 11338},
                {"mediaType": "params", "size": 120},
            ],
        }
        self.assertEqual(sum(layer["size"] for layer in layers(manifest)), MODEL_BYTES)
        manifest["layers"][1]["size"] += 1
        with self.assertRaises(ValueError):
            layers(manifest)
        manifest["layers"][1]["size"] -= 1
        manifest["layers"][1]["mediaType"] = "application/vnd.ollama.image.model"
        with self.assertRaises(ValueError):
            layers(manifest)

    def test_standalone_connections_are_private_and_owned(self):
        def socket(port, *, host="127.0.0.1", listen=False):
            addr = SimpleNamespace(ip=host, port=port)
            return SimpleNamespace(
                laddr=addr,
                raddr=None if listen else addr,
                status="LISTEN" if listen else "ESTABLISHED",
            )

        incoming = socket(21001)
        incoming.raddr = SimpleNamespace(ip="127.0.0.1", port=54782)
        sockets = [socket(4103), socket(21001, listen=True), socket(21001), incoming]
        process = SimpleNamespace(
            children=lambda **kwargs: [], net_connections=lambda **kwargs: sockets
        )
        with patch(
            "scripts.portal_recipe.linux.psutil.net_connections", return_value=[]
        ):
            self.assertFalse(agent_route(process, 4103, standalone=True))
            self.assertTrue(agent_route(process, 4103))
            for forbidden in (
                socket(11434),
                socket(4102),
                socket(4103, host="192.0.2.1"),
                socket(21002, host="0.0.0.0", listen=True),
            ):
                sockets.append(forbidden)
                self.assertTrue(agent_route(process, 4103, standalone=True))
                sockets.pop()

    def test_arithmetic_requires_a_single_correct_result(self):
        for result in ("31", "12 + 19 = 31.", "The result is 31."):
            self.assertTrue(correct_sum(result))
        for result in ("", "312", "-31", "12 + 19 = 30", "31 or 32", "3.31"):
            self.assertFalse(correct_sum(result))

    def test_code_is_checked_without_running_it(self):
        self.assertTrue(correct_code("```python\ndef double(x): return x * 2\n```"))
        self.assertFalse(
            correct_code("```python\nprint(1)\ndef double(x): return x * 2\n```")
        )
        self.assertTrue(correct_code("def double(x):\n    return x * 2"))
        self.assertFalse(correct_code("def double(x): return x + 2"))
        self.assertFalse(correct_code("print(1)\ndef double(x): return x * 2"))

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
