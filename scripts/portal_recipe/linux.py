"""Exécution CPU dans un espace réseau sans interface externe."""

import os
import subprocess
import time
from pathlib import Path
from types import SimpleNamespace

import httpx
import psutil

from .cluster import ROOT, Abort
from .provision import MANIFEST, MODEL_BYTES, OLLAMA_VERSION, PACKAGES

CLIENTS = ROOT / "artifacts/clients"


def check_isolation():
    from benchmarks.agents.linux_runner import check_isolation as private_network

    private_network()
    if (
        os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.getenv("GITHUB_REF")
        not in {
            "refs/heads/feat/portal-litellm-integration",
            "refs/heads/feat/portal-nginx-hardening",
            "refs/heads/feat/ubuntu-deployment",
            "refs/heads/feat/platform-devsecops",
            "refs/heads/feat/esigelec-readiness",
            "refs/heads/main",
        }
        or os.getenv("HOST_NETWORK_ID") == os.readlink("/proc/self/ns/net")
        or not os.getenv("HOST_NETWORK_ID")
        or any(
            os.getenv(name)
            for name in ("GITHUB_TOKEN", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
        )
        or "CapEff:\t0000000000000000"
        not in Path("/proc/self/status").read_text().splitlines()
    ):
        raise Abort("isolement Linux")
    if not psutil.net_if_stats()["lo"].isup:
        raise Abort("boucle locale")


class Engine:
    def __init__(self, trial):
        self.trial = trial
        self.process = None

    def start(self):
        check_isolation()
        self.trial.guard.check()
        home = self.trial.root / "ollama"
        home.mkdir()
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(home),
            "TMPDIR": str(home),
            "OLLAMA_HOST": "127.0.0.1:11434",
            "OLLAMA_MODELS": str(CLIENTS / "models"),
            "OLLAMA_NO_CLOUD": "1",
            "OLLAMA_NUM_PARALLEL": "1",
            "OLLAMA_MAX_LOADED_MODELS": "1",
            "OLLAMA_CONTEXT_LENGTH": "4096",
            "OLLAMA_KEEP_ALIVE": "5m",
            "CUDA_VISIBLE_DEVICES": "-1",
            "ROCR_VISIBLE_DEVICES": "-1",
            "OMP_NUM_THREADS": "4",
        }
        self.process = subprocess.Popen(
            [str(CLIENTS / "bin/ollama"), "serve"],
            cwd=home,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        with httpx.Client(
            base_url="http://127.0.0.1:11434", trust_env=False, timeout=1
        ) as client:
            for _ in range(120):
                self.trial.guard.check()
                if self.process.poll() is not None:
                    raise Abort("arrêt Ollama")
                try:
                    items = client.get("/api/tags").raise_for_status().json()["models"]
                    break
                except httpx.TransportError:
                    time.sleep(0.25)
            else:
                raise Abort("démarrage Ollama")
            if (
                len(items) != 1
                or items[0]["name"] != "qwen3:1.7b"
                or items[0]["digest"] != MANIFEST
                or items[0]["size"] != MODEL_BYTES
                or client.get("/api/ps").raise_for_status().json()["models"]
            ):
                raise Abort("inventaire Ollama")
        self.trial.record("Moteur CPU", OLLAMA_VERSION)
        self.trial.record("Manifeste", MANIFEST)
        for name, spec in PACKAGES.items():
            self.trial.record("Version " + name, spec[1])
        self.trial.record("Modèle vérifié", "qwen3:1.7b")
        self.trial.record("Réseau isolé", "lo")

    def stop(self):
        if self.process is None or self.process.poll() is not None:
            return
        self.process.terminate()
        try:
            self.process.wait(timeout=12)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=5)
            raise Abort("arrêt Ollama")
        self.trial.record("Arrêt Ollama", 1)


def agent_route(process, port, *, standalone=False, record=None):
    """Le serveur privé OpenCode utilise une socket éphémère détenue par le client."""
    try:
        children = [process, *process.children(recursive=True)]
        sockets = [
            item for child in children for item in child.net_connections(kind="inet")
        ]
    except psutil.NoSuchProcess:
        return False
    except psutil.AccessDenied:
        check_isolation()
        return any(
            (item.raddr and item.raddr.ip not in ("127.0.0.1", "::1"))
            or (item.status == psutil.CONN_LISTEN and item.laddr.ip != "127.0.0.1")
            for item in psutil.net_connections(kind="inet")
        )
    local = {"127.0.0.1", "::1"}
    allowed = {port}
    private_ports = set()
    if standalone:
        private_ports.update(
            item.laddr.port
            for item in sockets
            if item.status == psutil.CONN_LISTEN
            and item.laddr.ip in local
            and item.laddr.port >= 1024
        )
        allowed.update(private_ports)
        # L'adresse de découverte désactivée du profil est un port fermé.
        if not any(
            item.status == psutil.CONN_LISTEN and item.laddr.port == 1
            for item in psutil.net_connections(kind="inet")
        ):
            allowed.add(1)
    for item in sockets:
        if item.status == psutil.CONN_LISTEN and (
            item.laddr.ip not in local or not standalone
        ):
            if record:
                record("Écoute refusée", [item.laddr.ip in local, item.laddr.port])
            return True
        # Une connexion acceptée par le serveur privé présente le port source
        # éphémère du client comme destination dans /proc/net/tcp.
        incoming = item.laddr.ip in local and item.laddr.port in private_ports
        if item.raddr and (
            item.raddr.ip not in local
            or (not incoming and item.raddr.port not in allowed)
        ):
            if record:
                record(
                    "Destination refusée",
                    [
                        item.raddr.ip in local,
                        item.raddr.port,
                        item.laddr.port,
                        item.status,
                    ],
                )
            return True
    return False


def execute_agent(trial, args, work, env):
    from benchmarks.agents.linux_runner import execute

    class CPU:
        def sample(self):
            if trial.guard.low.is_set():
                return "RAM"
            return None

    check_isolation()
    started = time.monotonic()

    def network(process, port):
        return agent_route(
            process, port, standalone="--standalone" in args, record=trial.record
        )

    code, output, stop = execute(args, work, env, CPU(), 4103, network=network)
    trial.record("Durée " + trial.phase, round(time.monotonic() - started, 2))
    trial.record("Sortie " + trial.phase, [code, len(output)])
    if code or stop:
        categories = (
            "login",
            "not logged in",
            "auth",
            "permission",
            "invalid",
            "model",
            "error",
            "timeout",
            "connection",
            "401",
            "403",
            "404",
            "400",
            "429",
            "api error",
            "proxy",
            "network",
            "settings",
            "config",
            "tool",
            "mcp",
            "unsupported",
            "not found",
            "fetch",
            "retry",
            "no such",
            "denied",
            "failed",
            "error_during_execution",
            "is_error",
            "api_key",
            "invalid_request",
            "authentication_failed",
            "api_error",
            "error_max_turns",
        )
        markers = [word for word in categories if word.encode() in output.lower()]
        trial.record("Diagnostic " + trial.phase, [stop, markers])
    return SimpleNamespace(returncode=code, stdout=output, stderr=b"", stop=stop)
