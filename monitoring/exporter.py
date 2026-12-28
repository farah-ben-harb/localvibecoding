"""Loopback-only exporter for the laboratory. No credentials or raw payloads."""
import csv
import http.client
import json
import math
import os
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import psutil
from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram, disable_created_metrics, generate_latest
from prometheus_client.exposition import CONTENT_TYPE_LATEST
from prometheus_client.metrics_core import CounterMetricFamily

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from scripts.metric_snapshot import MODELS
from scripts.vault import STATE

HOST, PORT = "127.0.0.1", 9108
PG_READY = Path("D:/localvibecoding-lab/pgsql/bin/pg_isready.exe")
TOOLS = ("get_project_summary", "read_project_documentation", "get_repository_info",
         "list_github_issues", "get_issue_details", "list_pull_requests", "get_pull_request_details")
BUCKETS = (0.01, 0.05, 0.1, 0.5, 1, 2, 5, 10, 20, 30, 60, 120, 180)


def status_code(value):
    if type(value) is int:
        if value in (200, 400, 401, 403, 404, 413, 429):
            return str(value)
        if 500 <= value <= 599:
            return "5xx"
    return "other"


def gpu():
    fields = ("utilization.gpu", "memory.used", "memory.free", "memory.total", "temperature.gpu")
    try:
        output = subprocess.check_output(["nvidia-smi", "--query-gpu=" + ",".join(fields),
                                          "--format=csv,noheader,nounits"], timeout=4, stderr=subprocess.DEVNULL)
        values = next(csv.reader(output.decode("ascii").splitlines()))
    except (OSError, ValueError, StopIteration, subprocess.SubprocessError):
        return {}
    result = {}
    for field, raw in zip(fields, values):
        try:
            value = float(raw)
        except ValueError:
            continue
        if math.isfinite(value) and value >= 0:
            result[field] = value * 1048576 if field.startswith("memory.") else value
    return result


def http_ready(port, path):
    conn = http.client.HTTPConnection(HOST, port, timeout=1)
    try:
        conn.request("GET", path)
        return conn.getresponse().status == 200
    except (OSError, http.client.HTTPException):
        return False
    finally:
        conn.close()


def postgres_ready():
    try:
        return subprocess.run([str(PG_READY), "-h", HOST, "-p", "5432", "-U", "litellm_app",
                               "-d", "litellm", "-t", "1"], timeout=2, capture_output=True).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


class Tail:
    """Start at EOF, keep partial lines for the next scrape and bound each read."""
    def __init__(self, path):
        self.path = path
        self.offset = path.stat().st_size if path.exists() else 0
        self.oversized = False

    def records(self):
        if not self.path.exists():
            return
        with self.path.open("rb") as stream:
            if self.offset > os.fstat(stream.fileno()).st_size:
                self.offset = 0
                self.oversized = False
            stream.seek(self.offset)
            for _ in range(1000):
                line = stream.readline(8192)
                if len(line) == 8192 and not line.endswith(b"\n"):
                    self.offset = stream.tell()
                    self.oversized = True
                    continue
                if not line or not line.endswith(b"\n"):
                    break
                self.offset = stream.tell()
                if self.oversized:
                    self.oversized = False
                    continue
                try:
                    event = json.loads(line)
                except (ValueError, RecursionError):
                    continue
                if isinstance(event, dict):
                    yield event


class Tokens:
    def __init__(self, state):
        self.state = state

    def collect(self):
        try:
            marker = json.loads((self.state / "server.json").read_text(encoding="utf-8"))
            snapshot = json.loads((self.state / "gateway-tokens.json").read_text(encoding="utf-8"))
            if marker["pid"] != snapshot["pid"]:
                return
            data = snapshot["tokens"]
        except (OSError, ValueError, KeyError, TypeError):
            return
        if not isinstance(data, dict):
            return
        metric = CounterMetricFamily("lab_gateway_tokens", "Tokens reported by LiteLLM since startup",
                                     labels=["model", "direction"])
        for model in MODELS:
            if not isinstance(data.get(model), dict):
                continue
            for direction in ("input", "output"):
                value = data[model].get(direction)
                if type(value) in (float, int) and 0 <= value <= 2**53:
                    metric.add_metric([model, direction], value)
        yield metric


class Exporter:
    def __init__(self, state=STATE):
        self.registry = CollectorRegistry()
        self.registry.register(Tokens(state))
        self.gateway = Tail(state / "agent-metrics.jsonl")
        self.mcp = Tail(state / "mcp-events.jsonl")
        self.requests = Counter("lab_gateway_requests", "Completed inference requests", ["model", "status"],
                                registry=self.registry)
        self.duration = Histogram("lab_gateway_duration_seconds", "HTTP duration", ["model"],
                                  buckets=BUCKETS, registry=self.registry)
        self.ttft = Histogram("lab_gateway_ttft_seconds", "First visible stream event", ["model"],
                              buckets=BUCKETS, registry=self.registry)
        self.calls = Counter("lab_mcp_calls", "MCP calls", ["tool", "outcome"], registry=self.registry)
        self.latency = Histogram("lab_mcp_duration_seconds", "MCP execution time", ["tool"],
                                 buckets=BUCKETS, registry=self.registry)
        self.services = Gauge("lab_service_up", "Service readiness", ["service"], registry=self.registry)
        self.cpu = Gauge("lab_cpu_percent", "System CPU utilization", registry=self.registry)
        self.ram = Gauge("lab_ram_bytes", "System memory", ["state"], registry=self.registry)
        self.disk = Gauge("lab_disk_bytes", "Disk space", ["drive", "state"], registry=self.registry)
        self.gpu = Gauge("lab_gpu_percent", "GPU utilization", registry=self.registry)
        self.temperature = Gauge("lab_gpu_temperature_celsius", "GPU temperature", registry=self.registry)
        self.vram = Gauge("lab_vram_bytes", "GPU memory", ["state"], registry=self.registry)
        self.gpu_available = Gauge("lab_gpu_available", "GPU data available", registry=self.registry)
        for model in MODELS:
            for status in ("200", "401", "403", "429", "5xx"):
                self.requests.labels(model, status)
        for tool in TOOLS:
            for outcome in ("ok", "denied", "error"):
                self.calls.labels(tool, outcome)
        psutil.cpu_percent()

    def events(self):
        for event in self.gateway.records():
            model = event.get("model")
            model = model if model in MODELS else "other"
            self.requests.labels(model, status_code(event.get("status"))).inc()
            for key, histogram in (("ttft", self.ttft), ("seconds", self.duration)):
                value = event.get(key)
                if type(value) in (int, float) and 0 <= value <= 3600:
                    histogram.labels(model).observe(value)
        for event in self.mcp.records():
            tool = event.get("tool")
            tool = tool if tool in TOOLS else "unknown"
            outcome = "ok" if event.get("status") == "ok" else "denied" if event.get("denied") is True else "error"
            self.calls.labels(tool, outcome).inc()
            value = event.get("ms")
            if type(value) in (int, float) and 0 <= value <= 3600000:
                self.latency.labels(tool).observe(value / 1000)

    def hardware(self):
        self.cpu.set(psutil.cpu_percent())
        memory = psutil.virtual_memory()
        self.ram.labels("available").set(memory.available)
        self.ram.labels("used").set(memory.total - memory.available)
        for drive in ("C", "D"):
            disk = psutil.disk_usage(drive + ":\\")
            self.disk.labels(drive, "free").set(disk.free)
            self.disk.labels(drive, "used").set(disk.used)
        readings = gpu()
        self.gpu_available.set(bool(readings))
        for name, gauge in (("utilization.gpu", self.gpu), ("temperature.gpu", self.temperature)):
            gauge.set(readings.get(name, float("nan")))
        for field in ("used", "free", "total"):
            self.vram.labels(field).set(readings.get("memory." + field, float("nan")))

    def scrape(self):
        self.events()
        self.hardware()
        self.services.labels("litellm").set(http_ready(4000, "/health/liveliness"))
        self.services.labels("ollama").set(http_ready(11434, "/api/version"))
        self.services.labels("postgresql").set(postgres_ready())
        self.services.labels("grafana").set(http_ready(3000, "/api/health"))
        return generate_latest(self.registry)


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/metrics" or self.headers.get("Host") != f"{HOST}:{PORT}":
            self.send_error(404)
            return
        try:
            data = self.server.exporter.scrape()
        except (OSError, ValueError, psutil.Error):
            self.send_error(503)
            return
        self.send_response(200)
        self.send_header("Content-Type", CONTENT_TYPE_LATEST)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    disable_created_metrics()
    with HTTPServer((HOST, PORT), Handler) as server:
        server.exporter = Exporter()
        server.serve_forever()
