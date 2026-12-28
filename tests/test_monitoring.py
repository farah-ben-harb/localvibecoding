import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from prometheus_client import CollectorRegistry, Counter, generate_latest

from monitoring import exporter
from scripts import metric_snapshot


class MonitoringTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.state = Path(directory.name)
        self.model = metric_snapshot.MODELS[0]

    def test_gateway_events_only_once_and_no_untrusted_labels(self):
        log = self.state / "agent-metrics.jsonl"
        log.write_text('{"status":200}\n', encoding="utf-8")
        monitor = exporter.Exporter(self.state)
        with log.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"model": self.model, "seconds": 2, "ttft": 0.125, "status": 200}) + "\n")
            file.write('{"model":"untrusted","status":503,"message":"sensitive"}\n{"status":4')
        monitor.events()
        monitor.events()
        with log.open("a", encoding="utf-8") as file:
            file.write("29}\n")
        monitor.events()
        sample = monitor.registry.get_sample_value
        self.assertEqual(sample("lab_gateway_requests_total", {"model": self.model, "status": "200"}), 1)
        self.assertEqual(sample("lab_gateway_requests_total", {"model": "other", "status": "5xx"}), 1)
        self.assertEqual(sample("lab_gateway_requests_total", {"model": "other", "status": "429"}), 1)
        self.assertEqual(sample("lab_gateway_ttft_seconds_sum", {"model": self.model}), 0.125)
        self.assertEqual(sample("lab_gateway_duration_seconds_sum", {"model": self.model}), 2)
        raw = generate_latest(monitor.registry)
        self.assertNotIn(b"untrusted", raw)
        self.assertNotIn(b"sensitive", raw)

    def test_mcp_outcomes_and_milliseconds(self):
        monitor = exporter.Exporter(self.state)
        tool = "read_project_documentation"
        events = [{"tool": tool, "status": "ok", "ms": 100}, {"tool": tool, "denied": True, "ms": 25},
                  {"tool": "unexpected", "status": "invalid_arguments", "ms": 50}]
        (self.state / "mcp-events.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events), encoding="utf-8")
        monitor.events()
        sample = monitor.registry.get_sample_value
        for name, result in [(tool, "ok"), (tool, "denied"), ("unknown", "error")]:
            self.assertEqual(sample("lab_mcp_calls_total", {"tool": name, "outcome": result}), 1)
        self.assertEqual(sample("lab_mcp_duration_seconds_sum", {"tool": tool}), 0.125)

    def test_tail_discards_oversized_record_and_recovers(self):
        log = self.state / "agent-metrics.jsonl"
        tail = exporter.Tail(log)
        log.write_bytes(b"x" * 8192 + b'{"status":401}\n{"status":200}\n')
        self.assertEqual(list(tail.records()), [{"status": 200}])

    def test_native_counters_allowlist(self):
        registry = CollectorRegistry()
        inputs = Counter("litellm_input_tokens_metric", "", ["requested_model"], registry=registry)
        inputs.labels(self.model).inc(24)
        inputs.labels("untrusted").inc(10)
        outputs = Counter("litellm_output_tokens_metric", "", ["requested_model", "user"], registry=registry)
        outputs.labels(self.model, "private").inc(2)
        self.assertEqual(metric_snapshot.tokens(registry), {self.model: {"input": 24}})

    def test_snapshot_rejects_stale_and_invalid_data(self):
        marker = self.state / "server.json"
        marker.write_text('{"pid":1}', encoding="utf-8")
        snapshot = self.state / "gateway-tokens.json"
        reader = exporter.Tokens(self.state)
        for pid, data in [(2, {self.model: {"input": 10}}), (1, []), (1, {self.model: {"input": -1}})]:
            snapshot.write_text(json.dumps({"pid": pid, "tokens": data}), encoding="utf-8")
            self.assertFalse(any(f.samples for f in reader.collect()))
        snapshot.write_text(json.dumps({"pid": 1, "tokens": {self.model: {"input": 24}}}), encoding="utf-8")
        self.assertEqual(next(reader.collect()).samples[0].value, 24)

    @patch("monitoring.exporter.subprocess.check_output")
    def test_gpu_partial_and_unavailable(self, command):
        command.return_value = b"10, 1024, 800, 2048, N/A\n"
        values = exporter.gpu()
        self.assertEqual(values["memory.used"], 1024**3)
        self.assertNotIn("temperature.gpu", values)
        command.side_effect = FileNotFoundError
        self.assertEqual(exporter.gpu(), {})

    def test_dashboard_source(self):
        files = (exporter.ROOT / "monitoring/grafana/dashboards").glob("*.json")
        dashboards = [json.loads(file.read_text(encoding="utf-8")) for file in files]
        self.assertEqual({d["uid"] for d in dashboards}, {"lab-gateway", "lab-infra", "lab-mcp"})
        for dashboard in dashboards:
            for panel in dashboard["panels"]:
                self.assertEqual(panel["targets"][0]["datasource"]["uid"], "lab-prometheus")
