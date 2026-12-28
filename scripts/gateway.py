"""Entrée Windows du proxy local. Aucune clé dans les arguments ou les sorties."""
import json
import hmac
import os
from pathlib import Path
import secrets
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".gateway"
KEY = STATE / "master.secret"
CONFIG = ROOT / "config" / "litellm.yaml"
HOST, PORT = "127.0.0.1", 4000
ALIASES = {"local-qwen-1.7b", "local-qwen-4b"}
ADMIN_ROUTES = {"/key/generate", "/key/delete", "/key/update"}


def master_key(create=False):
    import win32crypt

    if create and not KEY.exists():
        secret = "sk-" + secrets.token_hex(32)
        encrypted = win32crypt.CryptProtectData(secret.encode(), "LiteLLM", None, None, None, 1)
        with KEY.open("xb") as file:
            file.write(encrypted)
    key = win32crypt.CryptUnprotectData(KEY.read_bytes(), None, None, None, 1)[1].decode()
    if not key.startswith("sk-") or len(key) != 67:
        raise ValueError("Clé locale invalide")
    return key


async def local_only(scope, receive, send):
    from starlette.responses import Response

    if scope["type"] == "lifespan":
        return await app(scope, receive, send)
    route = (scope.get("method"), scope.get("path"))
    if route[0] == "POST" and route[1] in ADMIN_ROUTES:
        auth = [v for k, v in scope["headers"] if k == b"authorization"]
        expected = b"Bearer " + os.environ["LITELLM_MASTER_KEY"].encode()
        if len(auth) != 1 or not hmac.compare_digest(auth[0], expected):
            return await Response(status_code=401)(scope, receive, send)
        if route[1] == "/key/update" and not (STATE / "quota-maintenance").is_file():
            return await Response(status_code=404)(scope, receive, send)
        return await app(scope, receive, send)
    if route == ("GET", "/health/liveliness"):
        return await app(scope, receive, send)
    if route == ("GET", "/v1/models"):
        return await app(scope, receive, send)
    if route == ("GET", "/metrics"):
        if (scope.get("client") or ("",))[0] != HOST or scope.get("query_string"):
            return await Response(status_code=403)(scope, receive, send)
        # La route native reste soumise au middleware d’authentification LiteLLM.
        return await app(dict(scope, path="/metrics/", raw_path=b"/metrics/"), receive, send)
    if __package__:
        from .agent_protocol import CHAT, MESSAGES, prepare, measurement, visible_event
    else:
        from agent_protocol import CHAT, MESSAGES, prepare, measurement, visible_event
    if route[0] != "POST" or route[1] not in (CHAT, MESSAGES):
        return await Response(status_code=404)(scope, receive, send)
    from starlette.requests import Request

    if any(k in (b"litellm-disable-message-redaction", b"litellm-api-key", b"x-litellm-api-key")
           for k, _ in scope["headers"]):
        return await Response(status_code=400)(scope, receive, send)
    request = Request(scope, receive)
    try:
        body = bytearray()
        async for part in request.stream():
            if len(body) + len(part) > 65536:
                return await Response(status_code=413)(scope, receive, send)
            body.extend(part)
        data = prepare(body, route[1], ALIASES)
        body = json.dumps(data).encode()
    except (ValueError, TypeError, KeyError, AttributeError):
        measurement(route[1], {}, 400, STATE / "agent-metrics.jsonl")
        return await Response(status_code=400)(scope, receive, send)
    started = time.monotonic()
    status, ttft, buffer = None, None, b""

    async def record(message):
        nonlocal status, ttft, buffer
        if message["type"] == "http.response.start":
            status = message["status"]
        if message["type"] == "http.response.body" and data.get("stream") and ttft is None:
            lines = (buffer + message.get("body", b"")).split(b"\n")
            buffer = lines.pop()
            if any(visible_event(line) for line in lines):
                ttft = round(time.monotonic() - started, 3)
                buffer = b""
        await send(message)
    try:
        return await app(scope, replay(body, receive), record)
    finally:
        measurement(route[1], data, status, STATE / "agent-metrics.jsonl",
                    ttft=ttft, seconds=round(time.monotonic() - started, 3))


def replay(body, receive):
    async def read():
        nonlocal body
        if body is None:
            return await receive()
        data, body = body, None
        return {"type": "http.request", "body": data, "more_body": False}
    return read


def serve():
    global app
    import asyncio
    from vault import database_url, read
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    STATE.mkdir(exist_ok=True)
    os.environ.update(
        LITELLM_MASTER_KEY=master_key(create=True),
        DATABASE_URL=database_url(),
        LITELLM_SALT_KEY=read("salt", create=True),
        PRISMA_BINARY_CACHE_DIR=str(STATE / "prisma"),
        PRISMA_QUERY_ENGINE_BINARY=str(STATE / "prisma/node_modules/prisma/query-engine-windows.exe"),
        # LiteLLM 1.115.0 utilise os.kill(pid, 0) dans ce watchdog.
        # Sous Windows cette opération termine le moteur au lieu de tester son état.
        PRISMA_HEALTH_WATCHDOG_ENABLED="false" if sys.platform == "win32" else "true",
        npm_config_cache=str(STATE / "npm"),
        PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"],
        LITELLM_LOCAL_MODEL_COST_MAP="true",
        LITELLM_TELEMETRY="False",
        HF_HUB_OFFLINE="1",
        CONFIG_FILE_PATH=str(CONFIG),
        NO_PROXY="127.0.0.1,localhost",
    )
    os.environ.pop("WORKER_CONFIG", None)
    os.environ.pop("LITELLM_LOG", None)
    import logging
    logging.disable(logging.CRITICAL)
    # Les sorties de bibliothèques tierces peuvent contenir des données sensibles.
    sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")
    import uvicorn
    from litellm.proxy.proxy_server import app
    from metric_snapshot import Publisher

    stop = STATE / ("stop-" + uuid.uuid4().hex)
    publisher = Publisher(STATE)

    class LocalServer(uvicorn.Server):
        async def on_tick(self, counter):
            if counter % 50 == 0:
                try:
                    await asyncio.to_thread(publisher.update)
                except OSError:
                    # Une panne de l’export ne doit pas interrompre l’inférence.
                    pass
            return stop.exists() or await super().on_tick(counter)

    server = LocalServer(uvicorn.Config(
        local_only, host=HOST, port=PORT, access_log=False, log_level="error",
        ws="none", proxy_headers=False, timeout_graceful_shutdown=15, loop="asyncio",
    ))
    marker = STATE / "server.json"
    marker.write_text(json.dumps({"pid": os.getpid(), "stop": stop.name}), encoding="utf-8")
    try:
        server.run()
    finally:
        stop.unlink(missing_ok=True)
        publisher.path.unlink(missing_ok=True)
        marker.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        serve()
    except Exception as error:
        print("Échec du démarrage", type(error).__name__, file=sys.stderr)
        sys.exit(1)
