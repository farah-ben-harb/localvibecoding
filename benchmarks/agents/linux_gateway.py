"""Local, single-attempt relay. Only the runner handles LiteLLM credentials."""
from contextlib import contextmanager
import hmac
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import secrets
import sys
from threading import Thread
import time
from uuid import uuid4

import httpx

from scripts.agent_protocol import CHAT, MESSAGES, prepare, visible_event

HOST = "127.0.0.1"
LIMIT = 65536


def client(port):
    return httpx.Client(base_url=f"http://{HOST}:{port}", trust_env=False,
                        follow_redirects=False, timeout=90)


def auth(key):
    return {"Authorization": "Bearer " + key}


def check_models(api, key, model):
    response = api.get("/v1/models", headers=auth(key), timeout=5)
    if response.status_code != 200 or [m["id"] for m in response.json()["data"]] != [model]:
        raise PermissionError("Catalogue ou accès inattendu")


@contextmanager
def temporary_key(api, admin, model):
    """Provision one restricted identity and verify revocation even after a failed attempt."""
    settings = dict(key_alias="agent-bench-" + uuid4().hex, models=[model], duration="30m",
                    rpm_limit=8, tpm_limit=8192, max_parallel_requests=1)
    response = api.post("/key/generate", json=settings, headers=auth(admin), timeout=10)
    if response.status_code != 200:
        raise PermissionError("Création de clé refusée")
    key = response.json()["key"]
    if not isinstance(key, str) or not key or key == admin:
        raise PermissionError("Identité invalide")
    try:
        check_models(api, key, model)
        yield key
    finally:
        deleted = api.post("/key/delete", json={"keys": [key]}, headers=auth(admin), timeout=10)
        if deleted.status_code != 200 or api.get("/v1/models", headers=auth(key), timeout=5).status_code not in (401, 403):
            raise PermissionError("Révocation non confirmée")


def authorized_body(raw, path, model, tools):
    data = prepare(raw, path, {model})
    for tool in data.get("tools", []):
        spec = tool if path == MESSAGES else tool["function"]
        if spec["name"] not in tools:
            raise PermissionError("Outil hors scénario")
    for message in data["messages"]:
        for call in message.get("tool_calls", []):
            if call["function"]["name"] not in tools:
                raise PermissionError("Appel hors scénario")
        if path == MESSAGES and isinstance(message["content"], list):
            for block in message["content"]:
                if block["type"] == "tool_use" and block["name"] not in tools:
                    raise PermissionError("Appel hors scénario")
    data["temperature"] = 0
    if path == CHAT and data.get("stream"):
        data["stream_options"] = {"include_usage": True}
    return data


def record_usage(event, row):
    usage = event.get("message", event).get("usage") or {}
    for target, keys in (("input", ("prompt_tokens", "input_tokens")),
                         ("output", ("completion_tokens", "output_tokens"))):
        for key in keys:
            value = usage.get(key)
            if type(value) is int and value >= 0:
                row[target] = value


def stream_lines(response, row, start):
    received = 0
    for line in response.iter_lines():
        received += len(line.encode()) + 1
        if received > 1024 * 1024:
            raise ValueError("Flux trop volumineux")
        if line.startswith("data:"):
            payload = line[5:].strip()
            if payload == "[DONE]":
                row["complete"] = row["route"] == CHAT
            else:
                event = json.loads(payload)
                record_usage(event, row)
                if event.get("type") == "message_stop" and row["route"] == MESSAGES:
                    row["complete"] = True
                if visible_event(line.encode()):
                    delta = event.get("delta") or (event.get("choices") or [{}])[0].get("delta", {})
                    field = "ttft" if delta.get("content") or delta.get("text") else "tool_ttft"
                    if row[field] is None:
                        row[field] = round(time.monotonic() - start, 4)
        yield (line + "\n").encode()


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def log_message(self, *args):
        return

    def send_error(self, code, message=None, explain=None):
        self.send_response(code)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def authorized(self):
        expected = "Bearer " + self.server.client_key
        return (self.headers.get_all("Host") == [f"{HOST}:{self.server.server_port}"]
                and not self.headers.get("Origin")
                and not self.headers.get("Transfer-Encoding")
                and len(self.headers.get_all("Authorization") or []) == 1
                and hmac.compare_digest(self.headers["Authorization"].encode(), expected.encode()))

    def do_GET(self):
        if not self.authorized():
            self.send_error(401)
        elif self.path != "/v1/models":
            self.send_error(404)
        else:
            body = json.dumps({"object": "list", "data": [{"id": self.server.model, "object": "model"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    def do_POST(self):
        self.headers_sent = False
        row = dict(status=400, route=self.server.route, ttft=None, tool_ttft=None, input=None,
                   output=None, complete=False)
        self.server.events.append(row)
        if not self.authorized():
            row["status"] = 401
        elif self.path != self.server.route:
            row["status"] = 403
        else:
            try:
                lengths = self.headers.get_all("Content-Length") or []
                if len(lengths) != 1 or not lengths[0].isdigit():
                    raise ValueError
                size = int(lengths[0])
                if size > LIMIT:
                    row["status"] = 413
                    # Drain a small excess before closing to avoid a TCP reset on Windows.
                    if size <= 2 * LIMIT:
                        self.rfile.read(size)
                else:
                    raw = self.rfile.read(size)
                    data = authorized_body(raw, self.path, self.server.model, self.server.tools)
                    self.forward(data, row)
                    return
            except PermissionError:
                row["status"] = 403
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError, IndexError):
                row["status"] = 400
            except (httpx.HTTPError, OSError):
                row["status"] = 502
        row["complete"] = False
        if not self.headers_sent:
            self.send_error(row["status"])

    def forward(self, data, row):
        start = time.monotonic()
        headers = auth(self.server.key)
        if self.path == MESSAGES:
            headers["anthropic-version"] = "2023-06-01"
        with self.server.api.stream("POST", self.path, json=data, headers=headers) as res:
            row["status"] = res.status_code
            if res.status_code != 200:
                self.send_error(res.status_code)
                return
            stream = data.get("stream", False)
            if not stream:
                body = res.read()
                record_usage(json.loads(body), row)
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream" if stream else "application/json")
            self.end_headers()
            self.headers_sent = True
            if stream:
                for chunk in stream_lines(res, row, start):
                    self.wfile.write(chunk)
            else:
                self.wfile.write(body)
                row["complete"] = True


class RelayServer(HTTPServer):
    # Linux permits rebinding TIME_WAIT sockets while refusing a live listener.
    # Windows SO_REUSEADDR may instead share a listening port.
    allow_reuse_address = sys.platform == "linux"


@contextmanager
def relay(api, key, model, port, agent, tools):
    """Bind before spawning the agent. A collision never reuses an existing service."""
    if agent not in {"opencode", "claude-code"}:
        raise ValueError("Client inconnu")
    with RelayServer((HOST, port), Handler) as server:
        server.api, server.key, server.model = api, key, model
        server.client_key = secrets.token_urlsafe(32)
        server.route = CHAT if agent == "opencode" else MESSAGES
        prefix = "fixture_" if agent == "opencode" else "mcp__fixture__"
        server.tools = {prefix + name for name in tools}
        server.events = []
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()
