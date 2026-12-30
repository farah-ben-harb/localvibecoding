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
READY = "trial:validated-run"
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
user default off resetpass ~* +@write +@transaction -@dangerous
user {USER} on #{digest} ~* &* +@read +@write +@connection +@transaction +@pubsub +@scripting -@dangerous +info +time +client|setname +client|id
"""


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
        self.expected_entries = None
        self.log = self.root / "redis.log"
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
        with self.log.open("ab") as output:
            self.server = subprocess.Popen(
                [os.environ["TRIAL_REDIS_BINARY"], str(self.config)],
                cwd=self.root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=output,
                stderr=subprocess.STDOUT,
            )
        for _ in range(60):
            self.trial.guard.check()
            if self.server.poll() is not None:
                diagnostic = self.log.read_bytes().lower()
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
        if self.client.get(MARKER) != self.marker.encode():
            raise Abort("marqueur Redis absent")
        info = self.client.info("persistence")
        if info["aof_enabled"] != 1 or info["aof_last_write_status"] != "ok":
            raise Abort("journal AOF")
        if self.client.info("memory")["maxmemory_policy"] != "noeviction":
            raise Abort("politique Redis")
        if recover:
            errors = self.client.info("errorstats")
            if (
                errors.get("errorstat_NOPERM")
                or b"aof-loading-client" in self.log.read_bytes().lower()
            ):
                raise Abort("relecture AOF incomplète")
            count = self.client.dbsize()
            self.trial.record("Entrées restaurées avant admission", count)
            if count != self.expected_entries:
                raise Abort("nombre d’entrées après relecture")
            if probe(self.client, self.marker):
                raise Abort("activation prématurée")
            self.trial.record("Ancienne autorisation de reprise rejetée", 1)
        self.client.set(READY, self.client.info("server")["run_id"])
        if not probe(self.client, self.marker):
            raise Abort("coordination indisponible")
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
        with connection(self.ca, secrets.token_urlsafe(24)) as incorrect:
            try:
                incorrect.ping()
            except redis.AuthenticationError:
                self.trial.record("Redis mauvais mot de passe refusé", 1)
            else:
                raise Abort("authentification Redis")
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

    def diagnostics(self):
        if self.server is None or self.server.poll() is not None:
            return
        stats = self.client.info("commandstats")
        for command in (
            "auth",
            "eval",
            "evalsha",
            "get",
            "set",
            "incr",
            "incrby",
            "ping",
            "hello",
        ):
            values = stats.get("cmdstat_" + command, {})
            if values:
                self.trial.record(
                    "Redis " + command,
                    [values["calls"], values["failed_calls"], values["rejected_calls"]],
                )
        for command, values in stats.items():
            if values.get("rejected_calls") and command.startswith("cmdstat_"):
                self.trial.record("Commande refusée", command[8:])
        errors = self.client.info("errorstats")
        for category in ("NOPERM", "NOAUTH", "WRONGPASS", "ERR", "NOSCRIPT", "OOM"):
            if "errorstat_" + category in errors:
                self.trial.record(
                    "Redis " + category, errors["errorstat_" + category]["count"]
                )
        for category in (
            "unknown ca",
            "bad certificate",
            "wrong version number",
            "certificate verify failed",
            "unexpected eof",
            "tlsv1 alert",
        ):
            self.trial.record(
                "TLS " + category,
                self.log.read_bytes().lower().count(category.encode()),
            )

    def counters(self):
        count = self.client.dbsize()
        self.trial.record("Entrées Redis", count)
        if count <= 1:
            raise Abort("coordination Redis inactive")

    def stop(self, *, crash=False):
        if crash:
            self.expected_entries = self.client.dbsize()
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
        self.server = None
        self.trial.record("Arrêt brutal Redis" if crash else "Arrêt Redis", 1)
