"""Qualification HTTPS en namespace isolé, sans fournisseur externe."""

import json
import os
import socket
import ssl
import subprocess
import time
from datetime import UTC, datetime, timedelta

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from portal.edge import AGENT_HOST, PORTAL_HOST, render
from scripts.portal_runtime import CHAT, MESSAGES, MODEL

from .checks import issue, login, make_client, models, operation, verify
from .cluster import Abort
from .e2e import wizard
from .fixture import prompt


def certificates(root):
    now = datetime.now(UTC)
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Portal test CA")])
    ca = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    base = (
        x509.CertificateBuilder()
        .issuer_name(issuer)
        .not_valid_before(now - timedelta(minutes=2))
        .not_valid_after(now + timedelta(hours=2))
    )
    cert = (
        base.subject_name(issuer)
        .serial_number(x509.random_serial_number())
        .public_key(ca.public_key())
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(ca, hashes.SHA256())
    )
    public = root / "ca.crt"
    public.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    for label, name in (("portal", PORTAL_HOST), ("agents", AGENT_HOST)):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, name)])
        leaf = (
            base.subject_name(subject)
            .serial_number(x509.random_serial_number())
            .public_key(key.public_key())
            .add_extension(
                x509.BasicConstraints(ca=False, path_length=None), critical=True
            )
            .add_extension(
                x509.SubjectAlternativeName([x509.DNSName(name)]), critical=False
            )
            .sign(ca, hashes.SHA256())
        )
        (root / (label + ".crt")).write_bytes(
            leaf.public_bytes(serialization.Encoding.PEM)
        )
        (root / (label + ".key")).write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
    return ssl.create_default_context(cafile=str(public))


class Edge:
    hosts = (PORTAL_HOST, AGENT_HOST)

    def __init__(self, trial):
        self.trial = trial
        self.process = None
        self.trust = certificates(trial.root)

    async def admin(self, scope, receive, send):
        from scripts.ubuntu_service import Admin

        trial = self.trial
        service = Admin(service=trial.service, master=trial.master, proof=trial.proof)
        if scope["type"] != "http" or scope["path"] != "/key/generate":
            return await service(scope, receive, send)
        status = None

        async def verify_generation(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            if message["type"] == "http.response.body" and status == 200:
                issued = json.loads(message["body"])["key"]
                trial.channels.issued.append(issued)
                trial.channels.secrets.append(issued)
            await send(message)

        return await service(scope, receive, verify_generation)

    def start(self):
        self.trial.phase = "Nginx"
        self.trial.guard.check()
        root = self.trial.root
        config = root / "nginx.conf"
        config.write_text(render(root), encoding="utf-8")
        args = [os.environ["TRIAL_NGINX"], "-p", str(root), "-c", str(config)]
        options = {
            "cwd": root,
            "env": self.trial.cluster.env,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.DEVNULL,
            "stderr": subprocess.DEVNULL,
        }
        result = subprocess.run(
            [*args, "-t"],
            check=False,
            timeout=8,
            **{**options, "stderr": subprocess.PIPE},
        )
        if result.returncode:
            for marker in (
                b"directive",
                b"permission denied",
                b"certificate",
                b"file",
                b"syntax",
                b"invalid",
            ):
                if marker in result.stderr.lower():
                    self.trial.record("Diagnostic Nginx", marker.decode())
            raise Abort("nginx -t")
        self.trial.record("nginx -t", 0)
        self.process = subprocess.Popen([*args, "-g", "daemon off;"], **options)
        for _ in range(60):
            self.trial.guard.check()
            if self.process.poll() is not None:
                raise Abort("arrêt Nginx")
            try:
                with (
                    socket.create_connection(("127.0.0.1", 443), timeout=1) as sock,
                    self.trust.wrap_socket(sock, server_hostname=PORTAL_HOST),
                ):
                    self.trial.record("HTTPS 443", 1)
                    return
            except ConnectionRefusedError:
                time.sleep(0.1)
        raise Abort("démarrage HTTPS")

    def stop(self):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=5)
                raise Abort("arrêt Nginx")
            self.trial.record("Arrêt Nginx", 1)


def tls_checks(trial):
    trial.phase = "TLS"
    for host in trial.edge.hosts:
        with (
            socket.create_connection(("127.0.0.1", 443), timeout=3) as sock,
            trial.edge.trust.wrap_socket(sock, server_hostname=host) as tls,
        ):
            trial.record("Chaîne " + host, tls.version())
        for context, name in (
            (ssl.create_default_context(), host),
            (trial.edge.trust, "inconnu.lab.test"),
        ):
            with socket.create_connection(("127.0.0.1", 443), timeout=3) as sock:
                try:
                    context.wrap_socket(sock, server_hostname=name)
                except ssl.SSLError:
                    trial.record("Rejet TLS", 1)
                else:
                    raise Abort("TLS non vérifié")


def stream_checks(trial, agents, auth):
    trial.phase = "SSE"
    body = {**prompt(MODEL), "stream": True, "stream_options": {"include_usage": True}}
    fixture = trial.channels.fixture
    content = ""
    end = False
    with agents.stream("POST", CHAT, headers=auth, json=body) as response:
        if response.status_code != 200 or not response.headers.get(
            "content-type", ""
        ).startswith("text/event-stream"):
            raise Abort("flux SSE")
        for line in response.iter_lines():
            if not line.startswith("data: "):
                continue
            if line == "data: [DONE]":
                end = True
                break
            for choice in json.loads(line[6:]).get("choices", []):
                part = choice.get("delta", {}).get("content") or ""
                if part and not content and fixture.completed.is_set():
                    raise Abort("mise en tampon du flux")
                content += part
    if content != "firstsecond" or not end:
        raise Abort("ordre SSE")
    trial.record("SSE progressif et terminé", 200)


def exercise(trial):
    tls_checks(trial)
    trial.phase = "frontières HTTPS"
    portal = make_client(trial, trial.portal_origin, tls=True)
    agents = make_client(trial, trial.gateway.agent_origin, tls=True)
    for client, method, path, status, options in (
        (portal, "GET", "/", 200, {}),
        (portal, "GET", "/api/status", 200, {}),
        (portal, "GET", "/api/dashboard", 401, {}),
        (portal, "GET", "/v1/models", 404, {}),
        (portal, "GET", "/health", 404, {}),
        (portal, "POST", "/api/login", 413, {"content": b"x" * 8193}),
        (agents, "GET", "/v1/models", 401, {}),
        (agents, "DELETE", "/v1/models", 405, {}),
        (agents, "GET", "/v1/models", 403, {"headers": {"Cookie": "deny=1"}}),
        (agents, "GET", "/v1/models", 421, {"headers": {"Host": PORTAL_HOST}}),
        (
            agents,
            "POST",
            MESSAGES,
            413,
            {"content": b"x" * 65537, "headers": {"Authorization": "Bearer invalid"}},
        ),
        (agents, "POST", MESSAGES + "?beta=true&other=1", 404, {}),
        (agents, "POST", "/v1/%6dessages", 404, {}),
        (agents, "POST", "/key/generate", 404, {}),
        (agents, "POST", "/user/new", 404, {}),
        (agents, "GET", "/api/admin/audit", 404, {}),
    ):
        result = verify(
            trial,
            method + " " + path,
            client.request(method, path, **options),
            (status,),
        )
        if result.headers.get("cache-control") != "no-store":
            raise Abort("cache HTTP")
    admin = login(trial, "admin")
    student = login(trial, "alpha")
    beta = login(trial, "beta")
    path = "/api/admin/users/" + trial.users["alpha"]
    verify(trial, "RBAC", student.post(path + "/sync", json={}), (403,))
    verify(
        trial,
        "CSRF",
        student.post(
            "/api/keys", json=operation(), headers={"x-csrf-token": "invalid"}
        ),
        (403,),
    )
    policy = {"enabled": True, "models": [MODEL], "quota": {"rpm": 2, "tpm": 2048}}
    verify(trial, "Profil", admin.put(path, json=policy), (200,))
    verify(trial, "Synchronisation", admin.post(path + "/sync", json={}), (200,))
    verify(
        trial,
        "Session invalidée après modification des droits",
        student.get("/api/session"),
        (401,),
    )
    student = login(trial, "alpha")
    key = issue(trial, student, "Création HTTPS")
    for agent in ("claude", "opencode"):
        wizard(trial, student, key, agent)
    models(trial, agents, key, "Modèles", [MODEL])
    auth = {"Authorization": "Bearer " + key["secret"]}
    verify(
        trial,
        "Propriété",
        beta.post("/api/keys/" + key["alias"] + "/rotate", json=operation()),
        (403,),
    )
    verify(
        trial,
        "Canal injecté",
        agents.get("/v1/models", headers={**auth, "x-trial-channel": "blocked"}),
        (403,),
    )
    verify(
        trial,
        "Clé maître refusée",
        agents.get("/v1/models", headers={"Authorization": "Bearer " + trial.master}),
        (403,),
    )
    while time.time() % 60 > 10:
        trial.guard.check()
        time.sleep(0.25)
    trial.phase = "quotas HTTPS"
    verify(
        trial,
        "Messages Claude",
        agents.post(MESSAGES + "?beta=true", headers=auth, json=prompt(MODEL)),
        (200,),
    )
    stream_checks(trial, agents, auth)
    verify(trial, "RPM", agents.post(CHAT, headers=auth, json=prompt(MODEL)), (429,))
    rotated = issue(trial, student, "Rotation", "/api/keys/" + key["alias"] + "/rotate")
    models(trial, agents, key, "Ancienne clé", None)
    verify(
        trial,
        "RPM après rotation",
        agents.post(
            CHAT,
            headers={"Authorization": "Bearer " + rotated["secret"]},
            json=prompt(MODEL),
        ),
        (429,),
    )
    trial.coordination.stop(crash=True)
    verify(
        trial,
        "Redis indisponible",
        agents.post(
            CHAT,
            headers={"Authorization": "Bearer " + rotated["secret"]},
            json=prompt(MODEL),
        ),
        (503,),
    )
    if len(trial.channels.fixture.calls) != 2:
        raise Abort("requête refusée transmise")
    trial.coordination.start(recover=True)
    verify(
        trial,
        "Révocation",
        student.post("/api/keys/" + rotated["alias"] + "/revoke", json=operation()),
        (200,),
    )
    models(trial, agents, rotated, "Clé révoquée", None)
    data = trial.metrics.export()
    if any(secret.encode() in data for secret in trial.channels.secrets):
        raise Abort("Secret dans les métriques")
    for expected in (
        b'portal_requests_total{route="chat",status="429"} 2.0',
        b'portal_requests_total{route="chat",status="503"} 1.0',
        b'portal_first_token_seconds_count{route="chat"} 1.0',
    ):
        if expected not in data:
            raise Abort("Métriques du relais divergentes")
    trial.record("Métriques SSE et refus HTTPS vérifiés", 1)
    trial.phase = "verdict"
