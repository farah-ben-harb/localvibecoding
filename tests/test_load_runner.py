import asyncio
import csv
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from benchmarks.load import load_runner as load


class LoadTests(unittest.IsolatedAsyncioTestCase):
    async def probe(self, handler, timeout=1):
        async with httpx.AsyncClient(base_url=load.endpoint(4000), transport=httpx.MockTransport(handler)) as client:
            return await load.sample(client, "test", {}, "OK", timeout, 1, time.perf_counter())

    async def test_stream_metadata_and_usage(self):
        def answer(request):
            self.assertEqual(request.url.path, "/v1/chat/completions")
            return httpx.Response(200, text=(
                'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"O"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":"K"}}]}\n\n'
                'data: {"usage":{"prompt_tokens":7,"completion_tokens":2},"choices":[]}\n\n'
                'data: [DONE]\n\n'))

        row = await self.probe(answer)
        self.assertEqual((row["result"], row["correct"], row["input_tokens"], row["output_tokens"]),
                         ("ok", True, 7, 2))
        self.assertLessEqual(row["ttft_s"], row["latency_s"])
        self.assertGreater(row["visible_span_s"], 0)
        self.assertNotIn("OK", json.dumps(row))

    async def test_incomplete_stream_and_missing_usage(self):
        text = 'data: {"choices":[{"delta":{"content":"OK"}}]}\n\n'
        row = await self.probe(lambda req: httpx.Response(200, text=text))
        self.assertEqual(row["result"], "incomplete")
        row = await self.probe(lambda req: httpx.Response(200, text=text + 'data: [DONE]\n\n'))
        self.assertEqual(row["result"], "ok")
        self.assertIsNone(row["output_tokens"])
        self.assertIsNone(load.summarize([row], 1, 1)["tokens_s"])

    async def test_protocol_errors_and_iam(self):
        for status, label in [(401, "iam"), (403, "iam"), (429, "rate_limited"), (503, "unavailable")]:
            row = await self.probe(lambda req: httpx.Response(status, text="ignored"))
            self.assertEqual(row["result"], label)
            self.assertNotIn("ignored", json.dumps(row))
        row = await self.probe(lambda req: httpx.Response(200, text="data: !\n\n"))
        self.assertEqual(row["result"], "protocol")

    async def test_excessive_stream_is_rejected(self):
        data = {"choices": [{"delta": {"content": "x" * 65537}}]}
        row = await self.probe(lambda req: httpx.Response(200, text="data: " + json.dumps(data) + "\n"))
        self.assertEqual(row["result"], "protocol")

    def test_four_users_need_memory_headroom(self):
        previous = {"users": 2, "free_min_mib": 3200, "stop": None, "vram_peak_mib": 667}
        with patch("psutil.virtual_memory") as vm:
            vm.return_value.available = 4095 * 1048576
            self.assertFalse(load.allow_next(previous, 4))
            vm.return_value.available = 4096 * 1048576
            self.assertTrue(load.allow_next(previous, 4))
            self.assertFalse(load.allow_next(dict(previous, vram_peak_mib=None), 4))
            self.assertFalse(load.allow_next(dict(previous, stop="quality"), 4))

    async def test_timeout(self):
        async def late(req):
            await asyncio.sleep(1)

        self.assertEqual((await self.probe(late, 0.01))["result"], "timeout")

    async def test_concurrent_users(self):
        ready = asyncio.Event()
        seen = set()

        async def answer(req):
            seen.add(req.headers["Authorization"])
            if len(seen) == 2:
                ready.set()
            await ready.wait()
            return httpx.Response(200, text='data: {"choices":[{"delta":{"content":"OK"}}]}\n\ndata: [DONE]\n\n')

        cfg = dict(load.SCENARIOS["capacity"], expected="OK", requests_per_user=1, timeout_s=1)
        with patch.object(load, "MIN_START", 0), patch.object(load, "MIN_RUN", 0), patch.object(load, "vram_mib"):
            async with httpx.AsyncClient(base_url=load.endpoint(4000), transport=httpx.MockTransport(answer)) as client:
                result = await load.stage(client, ["a", "b"], cfg, True)
        self.assertEqual(result["success"], 2)

    async def test_manual_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            marker = Path(tmp) / "stop"
            marker.touch()
            with patch.object(load, "STOP", marker):
                with self.assertRaises(MemoryError):
                    await load.stage(None, ["test"], load.SCENARIOS["capacity"], True)

    def test_stats_and_individual_rates(self):
        self.assertEqual(load.stats([1, 2, 3, 4, 5]), {"n": 5, "median": 3, "p95": 5})
        self.assertEqual(load.stats([])["p95"], None)
        rows = [dict(user=i, result="ok", input_tokens=3, output_tokens=10, correct=True,
                     latency_s=2, ttft_s=1, visible_span_s=0.9) for i in (1, 2)]
        result = load.summarize(rows, 5, 2)
        self.assertEqual(result["tokens_s"], 4)
        self.assertEqual([u["tokens_s"] for u in result["individual"]], [2, 2])
        self.assertEqual(result["requests_s"], 0.4)

    @patch("monitoring.exporter.gpu")
    def test_vram_units(self, gpu):
        gpu.return_value = {"memory.used": 699400192}
        self.assertEqual(load.vram_mib(), 667)
        gpu.return_value = {}
        self.assertIsNone(load.vram_mib())

    def test_export_without_payload(self):
        row = {"user": 1, "status": 200, "output_tokens": 2}
        report = {"stages": [{"users": 1, "warmup": True, "rows": [row]}]}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            load.export(report, folder)
            self.assertEqual(json.loads((folder / "results.json").read_text()), report)
            with (folder / "results.csv").open() as file:
                self.assertEqual(next(csv.DictReader(file))["output_tokens"], "2")
