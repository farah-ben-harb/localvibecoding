"""Observabilité globale du profil Ubuntu. Pas de données personnelles ni de corps persistés."""

import json
import logging
import math
import os
import subprocess
import time
from contextlib import contextmanager

import httpx
import psutil
from prometheus_client import (
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
    start_http_server,
)

from scripts.agent_protocol import CHAT, MESSAGES, visible_event

LOG = logging.getLogger("portal.metrics")
SERVICES = ("portal", "nginx", "litellm", "postgresql", "redis", "vllm")
ROUTES = {CHAT: "chat", MESSAGES: "messages", "/v1/models": "models"}


class Metrics:
    def __init__(self):
        self.log = None
        self.registry = CollectorRegistry()
        self.requests = Counter(
            "portal_requests",
            "Agent HTTP requests",
            ["route", "status"],
            registry=self.registry,
        )
        self.latency = Histogram(
            "portal_request_seconds", "HTTP duration", ["route"], registry=self.registry
        )
        self.ttft = Histogram(
            "portal_first_token_seconds",
            "First visible SSE event",
            ["route"],
            registry=self.registry,
        )
        self.tokens = Counter(
            "portal_tokens", "Reported tokens", ["direction"], registry=self.registry
        )
        self.service = Gauge(
            "portal_service_up",
            "Private service availability",
            ["service"],
            registry=self.registry,
        )
        self.redis = Gauge(
            "portal_redis_ok", "Redis state", ["check"], registry=self.registry
        )
        self.cpu = Gauge(
            "portal_cpu_percent", "CPU utilization", registry=self.registry
        )
        self.ram = Gauge(
            "portal_memory_available_bytes", "Available RAM", registry=self.registry
        )
        self.gpu = Gauge(
            "portal_gpu_percent", "GPU utilization", ["device"], registry=self.registry
        )
        self.vram = Gauge(
            "portal_vram_bytes",
            "GPU memory",
            ["device", "state"],
            registry=self.registry,
        )

    def sample(self, probes, coordination, gpu_rows=()):
        self.cpu.set(psutil.cpu_percent())
        self.ram.set(psutil.virtual_memory().available)
        for service in SERVICES:
            if service in probes:
                try:
                    healthy = probes[service]()
                except (
                    OSError,
                    ValueError,
                    httpx.HTTPError,
                    subprocess.SubprocessError,
                ):
                    healthy = False
                self.service.labels(service).set(int(healthy))
        self.service.labels("redis").set(int(bool(coordination)))
        for check in ("aof", "coordination"):
            self.redis.labels(check).set(int(coordination.get(check) is True))
        self.gpu.clear()
        self.vram.clear()
        for index, row in enumerate(gpu_rows):
            if index >= 16:
                break
            if "utilization.gpu" in row and 0 <= row["utilization.gpu"] <= 100:
                self.gpu.labels(str(index)).set(row["utilization.gpu"])
            for state in ("used", "total"):
                if (
                    "memory." + state in row
                    and math.isfinite(row["memory." + state])
                    and row["memory." + state] >= 0
                ):
                    self.vram.labels(str(index), state).set(row["memory." + state])

    def record(self, path, status, elapsed, first=None, usage=None):
        route = ROUTES.get(path, "other")
        status = str(status) if 100 <= status <= 599 else "other"
        self.requests.labels(route, status).inc()
        self.latency.labels(route).observe(elapsed)
        if first is not None:
            self.ttft.labels(route).observe(first)
        for direction, fields in (
            ("input", ("prompt_tokens", "input_tokens")),
            ("output", ("completion_tokens", "output_tokens")),
        ):
            value = next((usage[key] for key in fields if key in (usage or {})), None)
            if type(value) is int and 0 <= value < 2**31:
                self.tokens.labels(direction).inc(value)
        line = json.dumps(
            {"route": route, "status": status, "duration_ms": round(elapsed * 1000)}
        )
        LOG.info(line)
        if self.log is not None:
            try:
                print(line, file=self.log, flush=True)
            except OSError:
                pass

    def export(self):
        return generate_latest(self.registry)


class Instrumented:
    def __init__(self, app, metrics):
        self.app = app
        self.metrics = metrics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = time.monotonic()
        status = 503
        first = None
        usage = {}
        buffer = bytearray()
        stream = False

        async def observe(message):
            nonlocal status, first, stream
            if message["type"] == "http.response.start":
                status = message["status"]
                stream = (
                    dict(message.get("headers", []))
                    .get(b"content-type", b"")
                    .startswith(b"text/event-stream")
                )
            if (
                message["type"] == "http.response.body"
                and status == 200
                and scope["path"] in (CHAT, MESSAGES)
            ):
                buffer.extend(message.get("body", b""))
                if len(buffer) > 1024 * 1024:
                    buffer.clear()
                if not stream and not message.get("more_body"):
                    try:
                        values = json.loads(buffer).get("usage")
                        if isinstance(values, dict):
                            usage.update(values)
                    except (ValueError, AttributeError, RecursionError):
                        pass
                while stream and b"\n" in buffer:
                    line, _, rest = buffer.partition(b"\n")
                    buffer[:] = rest
                    if not line.startswith(b"data: "):
                        continue
                    try:
                        data = json.loads(line[6:])
                        if not isinstance(data, dict):
                            continue
                        if first is None and visible_event(line):
                            first = time.monotonic() - started
                        values = data.get("message", data).get("usage")
                        if isinstance(values, dict):
                            usage.update(values)
                    except (
                        ValueError,
                        KeyError,
                        TypeError,
                        AttributeError,
                        RecursionError,
                    ):
                        continue
            await send(message)

        try:
            await self.app(scope, receive, observe)
        finally:
            self.metrics.record(
                scope["path"], status, time.monotonic() - started, first, usage
            )


def gpu_rows():
    try:
        result = subprocess.run(
            [
                "/usr/bin/nvidia-smi",
                "--query-gpu=utilization.gpu,memory.used,memory.total",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            timeout=3,
            check=True,
        )
        return [
            {
                "utilization.gpu": float(cpu),
                "memory.used": float(used) * 2**20,
                "memory.total": float(total) * 2**20,
            }
            for cpu, used, total in (
                line.split(",") for line in result.stdout.decode("ascii").splitlines()
            )
        ]
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def service_probes(portal, agents, ca, proof):
    def ready(url, expected, headers=None):
        with httpx.Client(
            verify=ca, trust_env=False, timeout=2, follow_redirects=False
        ) as client:
            return client.get(url, headers=headers).status_code == expected

    return {
        "vllm": lambda: ready("http://127.0.0.1:8000/health", 200),
        "portal": lambda: ready(portal + "/api/status", 200),
        "nginx": lambda: ready(agents + "/v1/models", 401),
        "litellm": lambda: ready(
            "http://127.0.0.1:4101/health/liveliness", 200, {"x-trial-channel": proof}
        ),
        "postgresql": lambda: (
            subprocess.run(
                [
                    "/usr/lib/postgresql/16/bin/pg_isready",
                    "-h",
                    "127.0.0.1",
                    "-p",
                    "55433",
                    "-t",
                    "1",
                ],
                timeout=3,
                check=False,
                capture_output=True,
            ).returncode
            == 0
        ),
    }


def coordination_status(client, marker):
    import redis

    from scripts.portal_runtime import probe

    try:
        info = client.info("persistence")
        return {
            "aof": info["aof_enabled"] == 1 and info["aof_last_write_status"] == "ok",
            "coordination": probe(client, marker),
        }
    except (redis.RedisError, OSError, KeyError):
        return {}


@contextmanager
def exporter(metrics, port):
    server, thread = start_http_server(
        port, addr="127.0.0.1", registry=metrics.registry
    )
    try:
        yield
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)


def run():
    import ssl

    from portal.edge import validate_hosts
    from scripts.portal_runtime import connection

    portal, agents = os.environ["PORTAL_HOST"], os.environ["AGENT_HOST"]
    validate_hosts(portal, agents)
    ca = ssl.create_default_context(cafile=os.environ["PORTAL_CA"])
    probes = service_probes(
        "https://" + portal, "https://" + agents, ca, os.environ["PORTAL_CHANNEL"]
    )
    if os.getenv("PORTAL_VLLM") != "1":
        probes.pop("vllm")
    metrics = Metrics()
    with (
        connection(
            os.environ["PORTAL_REDIS_CA"], os.environ["PORTAL_REDIS_PASSWORD"]
        ) as client,
        exporter(metrics, 9111),
    ):
        while True:
            metrics.sample(
                probes,
                coordination_status(client, os.environ["PORTAL_REDIS_MARKER"]),
                gpu_rows(),
            )
            time.sleep(15)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run()
