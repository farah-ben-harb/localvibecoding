"""Worker et entrée des agents du portail connecté, indépendants du lanceur de recette."""

import asyncio
import hmac
import logging
import os
import sys
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import redis
import yaml
from starlette.requests import Request
from starlette.responses import Response

from portal.litellm import ROUTES
from portal.store import MODELS
from scripts.agent_protocol import CHAT, MESSAGES, prepare

PROFILE = Path(__file__).resolve().parents[1] / "config/portal-litellm.yaml"
MODEL = "local-qwen-1.7b"
WORKER = "http://127.0.0.1:4101"
INFERENCE = {("POST", CHAT), ("POST", MESSAGES)}
MARKER = "trial:coordination"
READY = "trial:validated-run"
PORT = 46379
HOST = "127.0.0.1"
USER = "coordination"


def connection(ca, password=None):
    return redis.Redis(
        host=HOST,
        port=PORT,
        username=USER if password else None,
        password=password,
        protocol=2,
        driver_info=None,
        ssl=True,
        ssl_cert_reqs="required",
        ssl_check_hostname=True,
        ssl_ca_certs=str(ca),
        socket_connect_timeout=0.5,
        socket_timeout=0.7,
        retry=redis.retry.Retry(redis.backoff.NoBackoff(), 0),
    )


def probe(client, marker):
    try:
        run_id = client.info("server")["run_id"]
        return (
            client.get(MARKER) == marker.encode()
            and client.get(READY) == run_id.encode()
        )
    except (redis.RedisError, OSError, KeyError):
        return False


def check_profile(path):
    profile = yaml.safe_load(path.read_text(encoding="utf-8"))
    settings = profile["general_settings"]
    redis_config = settings["coordination_redis"]
    if (
        settings.get("fail_closed_rate_limit_enforcement") is not True
        or redis_config
        != {
            "host": HOST,
            "port": PORT,
            "username": USER,
            "password": "os.environ/PORTAL_REDIS_PASSWORD",
            "ssl": True,
            "ssl_cert_reqs": "required",
            "ssl_check_hostname": True,
            "ssl_ca_certs": "os.environ/PORTAL_REDIS_CA",
            "socket_connect_timeout": 0.5,
            "socket_timeout": 0.7,
        }
        or settings.get("master_key") != "os.environ/LITELLM_MASTER_KEY"
        or profile["litellm_settings"].get("cache")
        or profile["litellm_settings"].get("telemetry") is not False
        or profile["litellm_settings"].get("turn_off_message_logging") is not True
        or profile["litellm_settings"].get("num_retries") != 0
    ):
        raise ValueError("Profil de coordination invalide")
    return profile


def permitted(scope, proof, *, quotas=False):
    if scope["type"] == "lifespan":
        return True
    if scope["type"] != "http" or not scope.get("client") or scope["client"][0] != HOST:
        return False
    route = (scope["method"], scope["path"])
    if (
        route not in ROUTES
        and route not in (("GET", "/v1/models"), ("GET", "/health/liveliness"))
        and not (quotas and route in INFERENCE)
    ):
        return False
    headers = [v for k, v in scope["headers"] if k == b"x-trial-channel"]
    return len(headers) == 1 and hmac.compare_digest(headers[0], proof)


def protected_worker(
    app, proof, *, quotas, coordination=None, marker=None, master=None
):
    if coordination is not None and (not marker or not probe(coordination, marker)):
        raise RuntimeError("Coordination indisponible au démarrage")

    async def filtered(scope, receive, send):
        if not permitted(scope, proof, quotas=quotas):
            return await Response(status_code=403)(scope, receive, send)
        if scope["type"] == "http":
            route = (scope["method"], scope["path"])
            if (
                master
                and route in INFERENCE | {("GET", "/v1/models")}
                and any(
                    k == b"authorization" and hmac.compare_digest(v, master)
                    for k, v in scope["headers"]
                )
            ):
                return await Response(status_code=403)(scope, receive, send)
            if (
                coordination is not None
                and route in INFERENCE
                and not await asyncio.to_thread(probe, coordination, marker)
            ):
                return await Response(status_code=503)(scope, receive, send)
            scope = {
                **scope,
                "headers": [
                    (k, v) for k, v in scope["headers"] if k != b"x-trial-channel"
                ],
            }
        return await app(scope, receive, send)

    return filtered


def coordinated_worker(app, proof):
    check_profile(Path(os.environ["CONFIG_FILE_PATH"]))
    if not os.environ["PORTAL_REDIS_PASSWORD"] or not os.environ["PORTAL_REDIS_MARKER"]:
        raise ValueError("Coordination obligatoire")
    client = connection(
        os.environ["PORTAL_REDIS_CA"], os.environ["PORTAL_REDIS_PASSWORD"]
    )
    try:
        worker = protected_worker(
            app,
            proof,
            quotas=True,
            coordination=client,
            marker=os.environ.pop("PORTAL_REDIS_MARKER"),
            master=("Bearer " + os.environ["LITELLM_MASTER_KEY"]).encode(),
        )
    except (RuntimeError, KeyError):
        client.close()
        raise
    return worker, client


class AgentEntrance:
    """Relais de boucle locale. Reconstruit les requêtes à partir du contrat des agents."""

    def __init__(self, proof, *, guard=None, blocked=(), model=MODEL):
        if model not in MODELS:
            raise ValueError("Alias interdit")
        self.model = model
        self.proof = proof
        self.guard = guard
        self.blocked = blocked
        self.events = [] if guard else None
        self.rejections = [] if guard else None

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return
        request = Request(scope, receive)
        path = request.url.path
        credentials = request.headers.getlist("authorization")
        if (
            not scope.get("client")
            or scope["client"][0] != HOST
            or (
                request.url.query
                and not (
                    request.method == "POST"
                    and path == MESSAGES
                    and request.url.query == "beta=true"
                )
            )
            or len(credentials) != 1
            or not credentials[0].startswith("Bearer sk-")
            or any(
                hmac.compare_digest(credentials[0], "Bearer " + value)
                for value in self.blocked
            )
            or any(
                key in request.headers
                for key in (
                    "x-api-key",
                    "litellm-api-key",
                    "x-litellm-api-key",
                    "litellm-disable-message-redaction",
                    "x-trial-channel",
                )
            )
        ):
            if self.rejections is not None:
                self.rejections.append(
                    [
                        "auth",
                        path in (MESSAGES, CHAT),
                        bool(request.url.query),
                        request.url.query == "beta=true",
                        len(credentials),
                        "x-api-key" in request.headers,
                    ]
                )
            return await Response(status_code=403)(scope, receive, send)
        if self.guard and self.guard.low.is_set():
            return await Response(status_code=503)(scope, receive, send)
        route = (request.method, path)
        options = {}
        if route in INFERENCE:
            body = bytearray()
            async for chunk in request.stream():
                if len(body) + len(chunk) > 65536:
                    return await Response(status_code=413)(scope, receive, send)
                body.extend(chunk)
            try:
                options["json"] = prepare(body, path, {self.model})
                if self.guard:
                    options["json"]["temperature"] = 0
                    if path == CHAT and options["json"].get("stream"):
                        options["json"]["stream_options"] = {"include_usage": True}
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                if self.rejections is not None:
                    import json

                    try:
                        data = json.loads(body)
                    except (ValueError, RecursionError):
                        data = {}
                    keys = (
                        "model",
                        "stream",
                        "messages",
                        "system",
                        "tools",
                        "output_config",
                        "thinking",
                        "context_management",
                        "metadata",
                        "max_tokens",
                        "temperature",
                        "parallel_tool_calls",
                        "stream_options",
                        "reasoning_effort",
                        "tool_choice",
                        "top_p",
                        "max_completion_tokens",
                        "stop_sequences",
                        "user",
                        "store",
                        "service_tier",
                        "max_output_tokens",
                        "extra_body",
                        "provider",
                        "cache_control",
                    )
                    known = (
                        [k for k in keys if k in data] if isinstance(data, dict) else []
                    )
                    self.rejections.append(
                        [
                            "corps",
                            type(exc).__name__,
                            len(body),
                            known,
                            len(data) if isinstance(data, dict) else None,
                            isinstance(data, dict) and data.get("model") == self.model,
                        ]
                    )
                return await Response(status_code=400)(scope, receive, send)
        elif route != ("GET", "/v1/models"):
            if self.rejections is not None:
                self.rejections.append(
                    ["route", path in ("/v1/messages/count_tokens", "/v1/responses")]
                )
            return await Response(status_code=403)(scope, receive, send)
        headers = {"Authorization": credentials[0], "x-trial-channel": self.proof}
        if path == MESSAGES:
            headers["anthropic-version"] = "2023-06-01"
        started = False
        try:
            async with (
                httpx.AsyncClient(
                    base_url=WORKER,
                    trust_env=False,
                    follow_redirects=False,
                    timeout=90,
                    headers=headers,
                ) as client,
                client.stream(request.method, path, **options) as response,
            ):
                if self.events is not None:
                    self.events.append([path, response.status_code])
                if response.status_code != 200:
                    return await Response(status_code=response.status_code)(
                        scope, receive, send
                    )
                kind = response.headers.get("content-type", "").split(";")[0]
                if kind not in ("application/json", "text/event-stream"):
                    return await Response(status_code=502)(scope, receive, send)
                await send(
                    {
                        "type": "http.response.start",
                        "status": 200,
                        "headers": [
                            (b"content-type", kind.encode()),
                            (b"cache-control", b"no-store"),
                        ],
                    }
                )
                started = True
                async for chunk in response.aiter_bytes():
                    if self.guard and self.guard.low.is_set():
                        break
                    await send(
                        {
                            "type": "http.response.body",
                            "body": chunk,
                            "more_body": True,
                        }
                    )
                await send({"type": "http.response.body", "body": b""})
        except httpx.HTTPError:
            if not started:
                await Response(status_code=503)(scope, receive, send)
            else:
                await send({"type": "http.response.body", "body": b""})


def vllm_route(alias):
    if alias not in MODELS:
        raise ValueError("Alias interdit")
    return {
        "model_name": alias,
        "litellm_params": {
            "model": "openai/" + alias,
            "api_base": "http://127.0.0.1:8000/v1",
            "api_key": "os.environ/PORTAL_ENGINE_TOKEN",
        },
    }


def vllm_profile(path, alias):
    config = check_profile(path)
    expected = check_profile(PROFILE)
    expected["model_list"] = [vllm_route(alias)]
    if config != expected or not os.environ.get("PORTAL_ENGINE_TOKEN"):
        raise ValueError("Profil vLLM non autorisé")


def local_profile():
    config = check_profile(PROFILE)
    if config["model_list"] != [
        {
            "model_name": MODEL,
            "litellm_params": {
                "model": "ollama_chat/qwen3:1.7b",
                "api_base": "http://127.0.0.1:11434",
                "num_ctx": 4096,
                "reasoning_effort": "none",
                "keep_alive": 0,
            },
        }
    ]:
        raise ValueError("Fournisseur interdit")
    if set(config) != {"model_list", "general_settings", "litellm_settings"} or any(
        "fallback" in name for name in config["litellm_settings"]
    ):
        raise ValueError("Routage interdit")
    return config


def run(*, vllm=None):
    import uvicorn

    proof = os.environ.pop("PORTAL_CHANNEL")
    if len(proof) < 32 or sys.argv[1:] not in (["worker"], ["agents"]):
        raise ValueError("Profil explicite requis")
    if sys.argv[1] == "agents":
        if "LITELLM_MASTER_KEY" in os.environ:
            raise ValueError("Clé maître interdite dans le canal agents")
        entrance = AgentEntrance(proof, blocked=(proof,), model=vllm or MODEL)
        from contextlib import nullcontext

        metrics_server = nullcontext()
        if os.getenv("PORTAL_METRICS") == "1":
            from monitoring.portal_metrics import Instrumented, Metrics, exporter

            metrics = Metrics()
            if os.getenv("PORTAL_METRICS_LOG") == "1":
                metrics.log = sys.__stdout__
            entrance = Instrumented(entrance, metrics)
            metrics_server = exporter(metrics, 9110)
        with metrics_server:
            uvicorn.run(
                entrance,
                host=HOST,
                port=4103,
                interface="asgi3",
                lifespan="off",
                access_log=False,
                proxy_headers=False,
                ws="none",
            )
        return
    if vllm:
        vllm_profile(Path(os.environ["CONFIG_FILE_PATH"]), vllm)
    else:
        os.environ["CONFIG_FILE_PATH"] = str(PROFILE)
        local_profile()
    db = urlsplit(os.environ["DATABASE_URL"])
    username, database = (
        ("portal_app", "/portal") if vllm else ("trial_app", "/portal_trial")
    )
    if (
        db.scheme != "postgresql"
        or db.username != username
        or not db.password
        or db.hostname != HOST
        or db.port != 55433
        or db.path != database
        or db.query not in ("", "connection_limit=3")
        or db.fragment
    ):
        raise ValueError("Cluster dédié requis")
    from litellm.proxy.proxy_server import app

    worker, client = coordinated_worker(app, proof.encode())
    try:
        uvicorn.run(
            worker,
            host=HOST,
            port=4101,
            access_log=False,
            proxy_headers=False,
            ws="none",
        )
    finally:
        client.close()


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    with open(os.devnull, "w", encoding="utf-8") as sink:
        sys.stdout = sys.stderr = sink
        run()
