"""Canaux locaux et certificat éphémère. La qualification exige une activation explicite."""

import hmac
import ipaddress
import json
import secrets
import ssl
import threading
import time
from datetime import UTC, datetime, timedelta

import httpx
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from portal.litellm import ROUTES
from portal.store import MODELS

from .cluster import Abort
from .fixture import CHAT, MESSAGES, agent_body

PROXY = "http://127.0.0.1:4101"
PORTAL = "https://127.0.0.1:8766"
FIELDS = {
    "/v2/user/info": {"user_id"},
    "/user/new": {
        "user_id",
        "user_role",
        "auto_create_key",
        "send_invite_email",
        "teams",
        "models",
        "rpm_limit",
        "tpm_limit",
    },
    "/user/update": {"user_id", "models", "rpm_limit", "tpm_limit"},
    "/key/list": {"return_full_object", "substring_matching", "page", "size"},
    "/key/generate": {
        "user_id",
        "key_alias",
        "models",
        "rpm_limit",
        "tpm_limit",
        "max_parallel_requests",
        "key_type",
        "duration",
        "auto_rotate",
    },
    "/key/delete": {"key_aliases"},
    "/user/daily/activity": {"user_id", "start_date", "end_date", "page", "page_size"},
}


def certificate(root):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Portal trial loopback")])
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(hours=2))
        .add_extension(
            x509.SubjectAlternativeName(
                [
                    x509.IPAddress(ipaddress.ip_address("127.0.0.1")),
                    x509.DNSName("portal.internal"),
                ]
            ),
            critical=False,
        )
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    public = root / "loopback.crt"
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private = root / "loopback.pem"
    phrase = secrets.token_bytes(32)
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(phrase),
        )
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        context.load_cert_chain(public, private, password=phrase)
    finally:
        private.unlink()
    return public, context


class Service:
    def __init__(self, app, port, guard, tls=None):
        self.guard = guard
        self.config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            proxy_headers=False,
            interface="asgi3",
            log_config=None,
            access_log=False,
            lifespan="off",
            ws="none",
            timeout_graceful_shutdown=5,
        )
        self.config.load()
        self.config.ssl = tls
        self.server = uvicorn.Server(self.config)
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def start(self):
        self.guard.check()
        self.thread.start()
        for _ in range(100):
            self.guard.check()
            if self.server.started:
                return
            if not self.thread.is_alive():
                break
            time.sleep(0.05)
        raise Abort("service local")

    def stop(self):
        if self.thread.ident is not None:
            self.server.should_exit = True
            self.thread.join(10)
            if self.thread.is_alive():
                raise Abort("arrêt service")


def valid_fields(path, fields):
    if not isinstance(fields, dict):
        return False
    if path == "/key/list":
        return set(fields) - FIELDS[path] in ({"user_id"}, {"key_alias"}) and all(
            fields.get(k) == v
            for k, v in (
                ("return_full_object", "true"),
                ("substring_matching", "false"),
                ("page", "1"),
                ("size", "100"),
            )
        )
    if set(fields) != FIELDS[path]:
        return False
    if path == "/user/new":
        return (
            fields["user_role"] == "internal_user_viewer"
            and fields["auto_create_key"] is False
            and fields["send_invite_email"] is False
            and fields["teams"] == []
        )
    if path == "/key/generate":
        return (
            fields["key_type"] == "llm_api"
            and fields["auto_rotate"] is False
            and fields["max_parallel_requests"] == 1
        )
    if path == "/key/delete":
        return (
            isinstance(fields["key_aliases"], list) and len(fields["key_aliases"]) == 1
        )
    return True


class Channels:
    def __init__(self, guard, master, service, proof):
        self.guard = guard
        self.master = master
        self.service = service
        self.proof = proof
        self.events = []
        self.worker_ports = (4101,)
        self.dispatches = []
        self.key_checks = []
        self.generation_checks = []
        self.fixture = None
        self.provider_requests = 0
        self.provider_denied = 0
        self.lose_reply = False
        self.secrets = [master, service, proof]
        self.issued = []

    async def provider(self, scope, receive, send):
        self.provider_requests += 1
        if scope["method"] == "GET" and scope["path"] == "/v1/models":
            result = JSONResponse(
                {
                    "object": "list",
                    "data": [{"id": name, "object": "model"} for name in MODELS],
                }
            )
        elif self.fixture is not None:
            result = await self.fixture.respond(Request(scope, receive))
            if result.status_code != 200:
                self.provider_denied += 1
        else:
            self.provider_denied += 1
            result = Response(status_code=403)
        await result(scope, receive, send)

    async def admin(self, scope, receive, send):
        request = Request(scope, receive)
        credentials = request.headers.getlist("authorization")
        if (
            (request.method, request.url.path) not in ROUTES
            or len(credentials) != 1
            or not hmac.compare_digest(
                credentials[0].encode(), ("Bearer " + self.service).encode()
            )
        ):
            return await Response(status_code=403)(scope, receive, send)
        try:
            if request.method == "GET":
                fields = dict(request.query_params)
            else:
                fields = json.loads(await request.body())
            if not valid_fields(request.url.path, fields):
                return await Response(status_code=400)(scope, receive, send)
        except (ValueError, TypeError):
            return await Response(status_code=400)(scope, receive, send)
        await self.forward(scope, receive, send, "Bearer " + self.master, fields)

    async def agents(self, scope, receive, send):
        request = Request(scope, receive)
        denied = Response(status_code=403)
        if request.url.query or self.guard.low.is_set():
            return await denied(scope, receive, send)
        credentials = request.headers.getlist("authorization")
        if len(credentials) != 1 or "x-api-key" in request.headers:
            return await denied(scope, receive, send)
        auth = credentials[0]
        if request.method == "GET" and request.url.path == "/v1/models":
            fields = {}
        elif self.fixture is not None:
            fields = await agent_body(request)
            if fields is None or auth.removeprefix("Bearer ") not in self.issued:
                return await denied(scope, receive, send)
        else:
            return await denied(scope, receive, send)
        if any(
            hmac.compare_digest(auth.encode(), ("Bearer " + value).encode())
            for value in self.secrets[:3]
        ):
            return await Response(status_code=403)(scope, receive, send)
        await self.forward(scope, receive, send, auth, fields)

    async def forward(self, scope, receive, send, auth, fields):
        path = scope["path"]
        method = scope["method"]
        if self.guard.low.is_set():
            return await Response(status_code=503)(scope, receive, send)
        options = {"params": fields} if method == "GET" else {"json": fields}
        port = 4101
        if path in (MESSAGES, CHAT):
            port = self.worker_ports[len(self.dispatches) % len(self.worker_ports)]
            self.dispatches.append(port)
        try:
            async with httpx.AsyncClient(
                base_url=f"http://127.0.0.1:{port}",
                trust_env=False,
                follow_redirects=False,
                timeout=9 if self.fixture else 4,
                headers={"Authorization": auth, "x-trial-channel": self.proof},
            ) as client:
                if path == MESSAGES:
                    client.headers["anthropic-version"] = "2023-06-01"
                response = await client.request(method, path, **options)
            self.events.append([method, path, response.status_code])
            if path in (MESSAGES, CHAT):
                if any(value.encode() in response.content for value in self.secrets):
                    raise Abort("secret en réponse d’agent")
                if response.status_code == 503:
                    self.events[-1].append(
                        "limiteur natif"
                        if b"fail_closed_rate_limit_enforcement" in response.content
                        else "indisponible"
                    )
                if response.status_code == 429:
                    reason = response.content.lower()
                    category = response.headers.get("rate_limit_type")
                    if category not in ("requests", "tokens", "max_parallel_requests"):
                        category = next(
                            (
                                term
                                for term in (
                                    "parallel",
                                    "rpm",
                                    "tpm",
                                    "requests",
                                    "tokens",
                                )
                                if term.encode() in reason
                            ),
                            "indéterminé",
                        )
                    scope_name = response.headers.get("rate_limited_by")
                    self.events[-1].extend(
                        [
                            category,
                            scope_name
                            if scope_name in ("user", "user_id", "api_key", "key")
                            else None,
                        ]
                    )
            headers = {"Cache-Control": "no-store"}
            if path in (MESSAGES, CHAT):
                headers["x-trial-worker"] = str(port)
            if response.status_code != 200:
                return await Response(
                    status_code=response.status_code, headers=headers
                )(scope, receive, send)
            payload = response.json()
            if path == "/key/list" and payload.get("keys"):
                for entry in payload["keys"]:
                    self.key_checks.append(
                        sorted(
                            k
                            for k in (
                                "key_alias",
                                "user_id",
                                "token",
                                "key_type",
                                "expires",
                                "models",
                                "allowed_routes",
                                "auto_rotate",
                                "tpm_limit",
                                "rpm_limit",
                            )
                            if entry.get(k) is not None
                        )
                    )
            if path == "/key/generate" and isinstance(payload.get("key"), str):
                self.generation_checks.append(
                    {
                        "fields": all(
                            payload.get(k) == fields[k]
                            for k in (
                                "key_alias",
                                "user_id",
                                "models",
                                "rpm_limit",
                                "tpm_limit",
                                "key_type",
                                "max_parallel_requests",
                            )
                        ),
                        "lifetime_s": int(fields["duration"][:-1]),
                        "remaining_s": round(
                            datetime.fromisoformat(payload["expires"]).timestamp()
                            - time.time(),
                            1,
                        ),
                    }
                )
                self.secrets.append(payload["key"])
                self.issued.append(payload["key"])
                if self.lose_reply:
                    self.lose_reply = False
                    return await Response(status_code=502)(scope, receive, send)
            if any(value.encode() in response.content for value in self.secrets[:3]):
                raise Abort("secret administratif en réponse")
            await JSONResponse(payload, headers=headers)(scope, receive, send)
        except (ValueError, httpx.HTTPError):
            await Response(status_code=502)(scope, receive, send)
