"""Redis privé du runner. Le mot de passe n’apparaît ni dans les arguments ni dans les fichiers."""

import hashlib
import ipaddress
import os
import secrets
import socket
import ssl
import subprocess
import time
from datetime import UTC, datetime, timedelta

import redis
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from .cluster import Abort

PORT = 46379
HOST = "127.0.0.1"
MARKER = "trial:coordination"
USER = "coordination"


def tls_files(directory):
    now = datetime.now(UTC)
    issuer = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Trial CA")])
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    for ca, key, filename in (
        (True, ca_key, "ca.crt"),
        (False, server_key, "redis.crt"),
    ):
        name = (
            issuer if ca else x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, HOST)])
        )
        builder = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(hours=2))
            .add_extension(
                x509.BasicConstraints(ca=ca, path_length=None), critical=True
            )
        )
        if not ca:
            builder = builder.add_extension(
                x509.SubjectAlternativeName(
                    [x509.IPAddress(ipaddress.ip_address(HOST))]
                ),
                critical=False,
            )
        cert = builder.sign(ca_key, hashes.SHA256())
        (directory / filename).write_bytes(
            cert.public_bytes(serialization.Encoding.PEM)
        )
    (directory / "redis.key").write_bytes(
        server_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )


def configuration(root, digest):
    return f"""bind {HOST}
protected-mode yes
port 0
tls-port {PORT}
tls-cert-file {root}/redis.crt
tls-key-file {root}/redis.key
tls-ca-cert-file {root}/ca.crt
tls-auth-clients no
tls-protocols "TLSv1.2 TLSv1.3"
daemonize no
dir {root}
save ""
appendonly yes
appendfsync always
aof-load-truncated no
maxmemory 256mb
maxmemory-policy noeviction
user default off
user {USER} on #{digest} ~* &* +@read +@write +@connection +@transaction +@pubsub +@scripting -@dangerous +info +client|setname +client|id
"""


def connection(ca, password=None):
    return redis.Redis(
        host=HOST,
        port=PORT,
        username=USER if password else None,
        password=password,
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
        return client.get(MARKER) == marker.encode()
    except (redis.RedisError, OSError):
        return False


class Coordination:
    def __init__(self, trial):
        self.trial = trial
        self.root = trial.root / "coordination"
        self.root.mkdir(mode=0o700)
        self.password = secrets.token_urlsafe(36)
        self.marker = secrets.token_urlsafe(24)
        trial.channels.secrets.extend([self.password, self.marker])
        self.ca = self.root / "ca.crt"
        self.server = None
        self.client = connection(self.ca, self.password)
        tls_files(self.root)
        digest = hashlib.sha256(self.password.encode()).hexdigest()
        self.config = self.root / "redis.conf"
        self.config.write_text(configuration(self.root, digest), encoding="ascii")

    def options(self):
        return {
            "TRIAL_REDIS_PASSWORD": self.password,
            "TRIAL_REDIS_MARKER": self.marker,
            "TRIAL_REDIS_CA": str(self.ca),
            "SSL_CERT_FILE": str(self.ca),
        }

    def start(self, *, recover=False):
        self.trial.guard.check()
        if self.server is not None:
            raise Abort("Redis déjà lancé")
        env = dict(
            self.trial.cluster.env, LD_LIBRARY_PATH=os.environ["TRIAL_REDIS_LIBS"]
        )
        self.server = subprocess.Popen(
            [os.environ["TRIAL_REDIS_BINARY"], str(self.config)],
            cwd=self.root,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
        )
        for _ in range(60):
            self.trial.guard.check()
            if self.server.poll() is not None:
                diagnostic = self.server.stdout.read().lower()
                for category in (
                    "acl",
                    "tls",
                    "certificate",
                    "bind",
                    "appendonly",
                    "config",
                    "permission",
                ):
                    if category.encode() in diagnostic:
                        self.trial.record("Diagnostic Redis", category)
                raise Abort("démarrage Redis")
            try:
                if self.client.ping():
                    break
            except (redis.RedisError, OSError):
                time.sleep(0.1)
        else:
            raise Abort("connexion Redis")
        if not recover:
            self.client.set(MARKER, self.marker, nx=True)
        if not probe(self.client, self.marker):
            raise Abort("marqueur Redis absent")
        info = self.client.info("persistence")
        if info["aof_enabled"] != 1 or info["aof_last_write_status"] != "ok":
            raise Abort("journal AOF")
        if self.client.info("memory")["maxmemory_policy"] != "noeviction":
            raise Abort("politique Redis")
        self.trial.record("Redis TLS et AOF" if not recover else "Redis restauré", 1)
        if not recover:
            self.verify_security()

    def verify_security(self):
        with connection(self.ca) as anonymous:
            try:
                anonymous.ping()
            except redis.AuthenticationError:
                self.trial.record("Redis sans authentification refusé", 1)
            else:
                raise Abort("Redis anonyme")
        with socket.create_connection((HOST, PORT), timeout=1) as sock:
            try:
                ssl.create_default_context().wrap_socket(sock, server_hostname=HOST)
            except ssl.SSLCertVerificationError:
                self.trial.record("Redis certificat inconnu refusé", 1)
            else:
                raise Abort("certificat Redis inconnu")
        with socket.create_connection((HOST, PORT), timeout=1) as sock:
            try:
                sock.sendall(b"PING\r\n")
                data = sock.recv(32)
            except ConnectionResetError:
                data = b""
            if data:
                raise Abort("Redis en clair")
        self.trial.record("Redis en clair refusé", 1)

    def counters(self):
        count = self.client.dbsize()
        self.trial.record("Entrées Redis", count)
        if count <= 1:
            raise Abort("coordination Redis inactive")

    def stop(self, *, crash=False):
        self.client.close()
        if self.server is None:
            return
        if self.server.poll() is None:
            if crash:
                self.server.kill()
            else:
                self.server.terminate()
            try:
                self.server.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.server.kill()
                self.server.wait(timeout=5)
                raise Abort("arrêt Redis")
        self.server.stdout.close()
        self.server = None
        self.trial.record("Arrêt brutal Redis" if crash else "Arrêt Redis", 1)
