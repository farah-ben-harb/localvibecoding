"""Offline checks. HTTP responses, GPU samples and client output are synthetic."""
from contextlib import redirect_stderr, redirect_stdout
import csv
import io
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx

from benchmarks.agents import linux_gateway as gateway
from benchmarks.agents import linux_metrics as metrics
from benchmarks.agents import linux_runner as runner
from benchmarks.agents.benchmark_runner import export, schedule
from benchmarks.agents.evaluator import TASKS
from benchmarks.agents.fixture import handle
from benchmarks.agents.summarize import summarize

MODEL = "lab-gpu"
TEST_KEY = "fixture-only"
BODY = {"model": MODEL, "messages": [{"role": "user", "content": "fixture"}], "stream": True}


class PlanTests(unittest.TestCase):
    def test_default_is_offline(self):
        output = io.StringIO()
        with patch.object(runner, "run") as run, redirect_stdout(output):
            runner.main(["--rounds", "3", "--gateway-port", "4200", "--engine-port", "8200",
                         "--relay-port", "4201", "--gpu", "0", "1"])
        run.assert_not_called()
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["trials"], [list(t) for t in schedule(False, 3)])
        self.assertEqual(plan["gateway_port"], 4200)
        self.assertEqual(plan["engine_port"], 8200)
        self.assertEqual(plan["relay_port"], 4201)
        self.assertEqual(plan["gpu"], [0, 1])

    def test_pilot_pairs_reverse_order(self):
        pairs = [runner.plan(runner.options(["--pilot-pair", str(i)])) for i in (1, 2)]
        self.assertEqual(pairs[0] + pairs[1], list(schedule(True, 1)))

    def test_reject_unsafe_arguments(self):
        for extra in (["--engine-port", "4000"], ["--relay-port", "8000"], ["--relay-port", "65536"],
                      ["--gateway-port", "80"], ["--gpu", "0", "0"], ["--model", "https://example.org"],
                      ["--vram-limit", "nan"], ["--run"], ["--run", "--admin-fd", "0", "--output", "new"]):
            with self.subTest(extra=extra), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                runner.options(["--rounds", "1", *extra])

    def test_profiles_are_scoped(self):
        for agent in ("opencode", "claude-code"):
            with self.subTest(agent=agent), tempfile.TemporaryDirectory() as temp:
                work = Path(temp).resolve() / "workspace"
                work.mkdir()
                with patch.dict(os.environ, {"GITHUB_TOKEN": "unrelated", "LITELLM_MASTER_KEY": "admin"}):
                    env = runner.isolated_env(work)
                endpoint = "http://127.0.0.1:4201"
                with patch("scripts.qualify_agents.subprocess.run"):
                    args, env = runner.prepare_client(
                        agent, "mcp", work, env, TEST_KEY, task=TASKS["mcp"], steps=4,
                        server=runner.HERE / "fixture.py", executable="/opt/client", model=MODEL, endpoint=endpoint,
                    )
                self.assertNotIn("GITHUB_TOKEN", env)
                self.assertNotIn("LITELLM_MASTER_KEY", env)
                self.assertNotIn(TEST_KEY, str(args))
                self.assertNotIn("CLAUDE_CODE_GIT_BASH_PATH", env)
                if agent == "opencode":
                    config = json.loads((work / "opencode.json").read_text(encoding="utf-8"))
                    self.assertEqual(config["providers"]["lab"]["settings"]["baseURL"], endpoint + "/v1")
                    self.assertEqual(set(config["providers"]["lab"]["models"]), {MODEL})
                    self.assertIn("lab/" + MODEL, args)
                    self.assertEqual(config["agents"]["lab"]["steps"], 4)
                else:
                    config = json.loads((work.parent / "settings.json").read_text(encoding="utf-8"))
                    self.assertEqual(config["permissions"]["allow"], ["mcp__fixture__get_number"])
                    self.assertIn("Bash", config["permissions"]["deny"])
                    self.assertEqual(env["ANTHROPIC_BASE_URL"], endpoint)
                    self.assertIn(MODEL, args)
                    self.assertEqual(args[args.index("--tools") + 1], "")

    def test_remote_and_engine_routes_rejected(self):
        agent = Mock()
        agent.children.return_value = []
        for address, expected in [(("127.0.0.1", 4201), False), (("127.0.0.1", 8200), True),
                                  (("192.0.2.1", 443), True)]:
            agent.net_connections.return_value = [SimpleNamespace(
                raddr=SimpleNamespace(ip=address[0], port=address[1]), status="ESTABLISHED")]
            self.assertEqual(runner.forbidden_route(agent, 4201), expected)


class GatewayTests(unittest.TestCase):
    def test_campaign_with_offline_fixtures(self):
        requests = []
        keys = set()

        def fake_api(req):
            path = req.url.path
            requests.append(path)
            if path == "/key/generate":
                key = "temporary-" + str(len(requests))
                keys.add(key)
                return httpx.Response(200, json={"key": key})
            if path == "/key/delete":
                keys.remove(json.loads(req.content)["keys"][0])
                return httpx.Response(200, json={})
            if path == "/v1/models":
                if req.headers.get("authorization", "")[7:] not in keys:
                    return httpx.Response(401)
                return httpx.Response(200, json={"data": [{"id": MODEL}]})
            return httpx.Response(200, json={"usage": {"input_tokens": 15, "output_tokens": 2}})

        def fake_engine(req):
            if req.url.path == "/metrics":
                return httpx.Response(200, text="vllm:kv_cache_usage_perc 0.1\n")
            return httpx.Response(200, json={"data": [{"id": MODEL, "max_model_len": 4096}]})

        def fake_client(command, work, env, monitor, port):
            secret = env.get("ANTHROPIC_AUTH_TOKEN") or env["LAB_OPENCODE_KEY"]
            self.assertNotIn(secret, keys)
            self.assertNotIn("admin-fixture", str(env))
            self.assertNotIn(secret, str(command))
            handle(work, "mcp", "get_number", {})
            (work.parent / "calls.jsonl").write_text('{"tool":"get_number","ok":true}\n', encoding="utf-8")
            path = gateway.MESSAGES if "ANTHROPIC_AUTH_TOKEN" in env else gateway.CHAT
            with gateway.client(port) as local:
                reply = local.post(path, headers=gateway.auth(secret), json=dict(BODY, stream=False))
            self.assertEqual(reply.status_code, 200)
            return 0, b'{"type":"result","result":"37"}\n', None

        card = {"total": 20000, "used": 12000, "utilization": 10, "temperature": 40, "power": 50}
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "new"
            args = runner.options(["--pilot-pair", "1", "--run", "--output", str(output),
                                   "--admin-fd", "3", "--gateway-port", "4300", "--engine-port", "8300"])
            api = httpx.Client(base_url="http://127.0.0.1:4300", transport=httpx.MockTransport(fake_api))
            engine = httpx.Client(base_url="http://127.0.0.1:8300", transport=httpx.MockTransport(fake_engine))
            with patch.object(runner, "check_isolation"), patch.object(runner, "campaign_lock"), \
                    patch.object(runner, "read_admin", return_value="admin-fixture"), \
                    patch.object(runner.shutil, "which", return_value="/opt/agent"), \
                    patch.object(runner, "client", side_effect=[api, engine]) as clients, \
                    patch.object(runner, "execute", side_effect=fake_client), \
                    patch("scripts.qualify_agents.subprocess.run"), \
                    patch.object(metrics, "gpu_snapshot", return_value={0: card}), \
                    patch.object(metrics.psutil, "virtual_memory", return_value=SimpleNamespace(
                        total=24000 * metrics.MIB, available=6000 * metrics.MIB)):
                runner.run(args, runner.plan(args))
            self.assertEqual([x.args[0] for x in clients.call_args_list], [4300, 8300])
            self.assertFalse(keys)
            self.assertEqual(requests.count("/key/delete"), 2)
            self.assertEqual({p.name for p in output.iterdir()}, {"results.json", "results.csv"})
            data = (output / "results.json").read_text(encoding="utf-8")
            self.assertNotIn("temporary-", data)
            self.assertEqual([row["success"] for row in json.loads(data)], [True, True])

    def test_key_scoped_and_revoked_on_failure(self):
        paths = []

        def upstream(req):
            paths.append(req.url.path)
            if req.url.path == "/key/generate":
                body = json.loads(req.content)
                self.assertEqual(body["models"], [MODEL])
                self.assertEqual(body["max_parallel_requests"], 1)
                self.assertEqual(body["duration"], "30m")
                return httpx.Response(200, json={"key": TEST_KEY})
            if req.url.path == "/key/delete":
                self.assertEqual(json.loads(req.content), {"keys": [TEST_KEY]})
                return httpx.Response(200, json={})
            if "/key/delete" in paths:
                return httpx.Response(401)
            return httpx.Response(200, json={"data": [{"id": MODEL}]})

        with httpx.Client(base_url="http://127.0.0.1:4200", transport=httpx.MockTransport(upstream)) as api:
            with self.assertRaisesRegex(RuntimeError, "test"):
                with gateway.temporary_key(api, "admin-fixture", MODEL):
                    raise RuntimeError("test")
        self.assertEqual(paths, ["/key/generate", "/v1/models", "/key/delete", "/v1/models"])

    def test_proxy_blocks_unauthorized_requests(self):
        upstream = Mock(side_effect=AssertionError("Aucune requête amont attendue"))
        with httpx.Client(transport=httpx.MockTransport(upstream)) as api:
            with gateway.relay(api, TEST_KEY, MODEL, 0, "claude-code", ["get_number"]) as server:
                with gateway.client(server.server_port) as local:
                    headers = gateway.auth(server.client_key)
                    self.assertEqual(local.get("/v1/models").status_code, 401)
                    self.assertEqual(local.get("/v1/models", headers=headers).json()["data"][0]["id"], MODEL)
                    self.assertEqual(local.post("/key/generate", headers=headers, json={}).status_code, 403)
                    self.assertEqual(local.post(gateway.CHAT, headers=headers, json=BODY).status_code, 403)
                    for payload, status in (
                        (dict(BODY, model="other"), 400), (dict(BODY, api_base="other"), 400),
                        (dict(BODY, tools=[{"name": "Bash", "input_schema": {}}]), 403),
                        (dict(BODY, messages=[{"role": "assistant", "content": [
                            {"type": "tool_use", "name": "Bash", "id": "test", "input": {}}]}]), 403),
                        (dict(BODY, messages=[{"role": "user", "content": [{"type": "image"}]}]), 400),
                        (dict(BODY, messages=[{"role": "user", "content": "x" * 65536}]), 413),
                    ):
                        self.assertEqual(local.post(gateway.MESSAGES, headers=headers, json=payload).status_code, status)
                with self.assertRaises(OSError):
                    with gateway.relay(api, TEST_KEY, MODEL, server.server_port, "opencode", []):
                        self.fail("Port réutilisé")
        upstream.assert_not_called()

    def test_protocols_and_usage(self):
        streams = {
            "opencode": [
                {"choices": [{"delta": {"role": "assistant"}}]},
                {"choices": [{"delta": {"tool_calls": [{}]}}]},
                {"choices": [{"delta": {"content": "37"}}]},
                {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 3}},
                "[DONE]",
            ],
            "claude-code": [
                {"type": "message_start", "message": {"usage": {"input_tokens": 12, "output_tokens": 0}}},
                {"type": "content_block_delta", "delta": {"partial_json": "{}"}},
                {"type": "content_block_delta", "delta": {"text": "37"}},
                {"type": "message_delta", "usage": {"output_tokens": 3}}, {"type": "message_stop"},
            ],
        }
        for agent, events in streams.items():
            def upstream(req):
                self.assertEqual(req.headers["authorization"], "Bearer " + TEST_KEY)
                body = json.loads(req.content)
                self.assertEqual(body["temperature"], 0)
                self.assertEqual(body["max_tokens"], 256)
                self.assertNotIn("metadata", body)
                if agent == "opencode":
                    self.assertTrue(body["stream_options"]["include_usage"])
                stream = "".join("data: " + (e if isinstance(e, str) else json.dumps(e)) + "\n\n" for e in events)
                return httpx.Response(200, content=stream.encode())

            with self.subTest(agent=agent), httpx.Client(base_url="http://127.0.0.1:4200",
                                                         transport=httpx.MockTransport(upstream)) as api:
                with gateway.relay(api, TEST_KEY, MODEL, 0, agent, ["get_number"]) as server:
                    with gateway.client(server.server_port) as local:
                        body = dict(BODY, max_tokens=1024)
                        if agent == "claude-code":
                            body["metadata"] = {"user_id": "private"}
                        response = local.post(server.route, json=body, headers=gateway.auth(server.client_key))
                    self.assertEqual(response.status_code, 200)
                    row = server.events[0]
                    self.assertTrue(row["complete"])
                    self.assertEqual((row["input"], row["output"]), (12, 3))
                    self.assertIsNotNone(row["ttft"])
                    self.assertIsNotNone(row["tool_ttft"])
                    self.assertNotIn(TEST_KEY, json.dumps(row))

    def test_truncated_stream_is_not_a_success(self):
        response = httpx.Response(200, content=b'data: {"choices":[{"delta":{"content":"37"}}]}\n\n')
        row = dict(route=gateway.CHAT, complete=False, ttft=None, tool_ttft=None)
        list(gateway.stream_lines(response, row, 0))
        self.assertFalse(row["complete"])


class ResourceTests(unittest.TestCase):
    def test_preemptions_and_missing_counters(self):
        engine = Mock()
        engine.get.return_value = httpx.Response(200, text="vllm:num_requests_waiting 2\n")
        self.assertEqual(metrics.engine_snapshot(engine), {"kv": None, "waiting": 2, "preemptions": None})
        card = {"total": 20000, "used": 1000, "temperature": None, "power": None, "utilization": 0}
        with patch.object(metrics, "gpu_snapshot", return_value={0: card}), \
                patch.object(metrics.psutil, "virtual_memory", return_value=SimpleNamespace(
                    total=24000 * metrics.MIB, available=6000 * metrics.MIB)):
            engine.get.side_effect = [httpx.Response(200, text=f"vllm:num_preemptions_total {n}\n") for n in (30, 32)]
            monitor = metrics.Monitor([0], engine, 0.9)
            self.assertIsNone(monitor.sample())
            self.assertEqual(monitor.sample(), "préemptions")
            self.assertEqual(monitor.report()["preemptions"], 2)

    def test_two_cards_and_missing_measurements(self):
        raw = "0, 20480, 12000, 67, 55, 120.5\n1, 20480, 11000, 53, 51, [N/A]\n"
        with patch.object(metrics.subprocess, "run", return_value=SimpleNamespace(stdout=raw)) as probe:
            cards = metrics.gpu_snapshot([0, 1])
            self.assertIn("--id=0,1", probe.call_args.args[0])
            self.assertIsNone(cards[1]["power"])
            self.assertEqual(cards[0]["used"], 12000)
            with self.assertRaises(ValueError):
                metrics.gpu_snapshot([0])

    def test_resource_stops(self):
        engine = Mock()
        engine.get.return_value = httpx.Response(200, text="vllm:kv_cache_usage_perc{model_name=\"test\"} 0.94\n")
        card = {"total": 20000, "used": 16000, "temperature": 44, "utilization": 65, "power": 101}
        with patch.object(metrics, "gpu_snapshot", return_value={0: card}), \
                patch.object(metrics.psutil, "virtual_memory", return_value=SimpleNamespace(
                    total=24000 * metrics.MIB, available=6000 * metrics.MIB)):
            monitor = metrics.Monitor([0], engine, 0.9)
            self.assertIsNone(monitor.sample())
            self.assertIsNone(monitor.sample())
            self.assertEqual(monitor.sample(), "KV")
            report = monitor.report()
            self.assertEqual(report["samples"], 3)
            self.assertEqual(report["vram_peak"], 16000)
            self.assertIsNone(report["queue_peak"])
            card["used"] = 19000
            self.assertEqual(monitor.sample(), "VRAM")
        with patch.object(metrics.psutil, "virtual_memory", return_value=SimpleNamespace(
                available=0, total=24000 * metrics.MIB)):
            self.assertEqual(monitor.sample(), "RAM")
            self.assertEqual(monitor.report()["free_min"], 0)

    def test_summary_requires_tool_evidence_and_redacts_results(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp).resolve()
            work = folder / "workspace"
            work.mkdir()
            handle(work, "mcp", "get_number", {})
            monitor = Mock()
            monitor.report.return_value = dict(ram_peak=2000, vram_peak=3000, cpu_mean=5, cpu_peak=10,
                                               gpu={"0": {"used": 3000}})
            event = dict(status=200, complete=True, input=12, output=3, ttft=0.1, tool_ttft=None)
            output = b'{"type":"result","result":"private</think>37"}\n'
            args = ("claude-code", "mcp", 1, "warm", MODEL, work, [event], output, 0, None, monitor, 0)
            row = runner.summarize_attempt(*args)
            self.assertFalse(row["success"])
            (folder / "calls.jsonl").write_text('{"tool":"get_number","ok":true}\n', encoding="utf-8")
            row = runner.summarize_attempt(*args)
            self.assertTrue(row["success"])
            self.assertEqual(summarize([row])["claude-code"]["warm"]["all"]["totals"]["success"], 1)
            export([row], folder)
            for name in ("results.json", "results.csv"):
                self.assertNotIn("private", (folder / name).read_text(encoding="utf-8"))
            with (folder / "results.csv").open(newline="", encoding="utf-8") as file:
                self.assertEqual(json.loads(next(csv.DictReader(file))["gpu"]), row["gpu"])
            event["complete"] = False
            self.assertFalse(runner.summarize_attempt(*args)["success"])
            event.update(complete=True, input=None)
            self.assertIsNone(runner.summarize_attempt(*args)["input"])

    @unittest.skipUnless(sys.platform == "linux", "Groupes de processus Linux")
    def test_process_timeout_and_pipe(self):
        read_fd, write_fd = os.pipe()
        with os.fdopen(write_fd, "wb") as stream:
            stream.write(b"fixture\n")
        self.assertEqual(runner.read_admin(read_fd), "fixture")
        with tempfile.TemporaryDirectory() as work, patch.object(runner, "TIMEOUT", 0.1), \
                patch.object(runner.psutil, "virtual_memory", return_value=SimpleNamespace(available=2**34)):
            code, out, stop = runner.execute(
                [sys.executable, "-I", "-B", "-c", "import time; time.sleep(20)"], work, {}, Mock(), 4201)
            self.assertEqual(stop, "timeout")
            self.assertNotEqual(code, 0)
            self.assertEqual(out, b"")

    @unittest.skipUnless(sys.platform == "linux", "Verrou de namespace Linux")
    def test_campaign_lock_is_exclusive(self):
        with runner.campaign_lock():
            with self.assertRaises(BlockingIOError), runner.campaign_lock():
                self.fail("Verrou réutilisé")
