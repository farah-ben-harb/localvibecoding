"""Préparation hors ligne d'une version Ubuntu. Aucun démarrage ni activation automatique."""

import argparse
import json
import platform
import re
import shutil
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = Path("/etc/localvibe")
DATA = Path("/var/lib/localvibe")
PG = Path("/usr/lib/postgresql/16/bin")
PORTS = (443, 4101, 4102, 4103, 8000, 8766, 9110, 9111, 46379, 55433)
VLLM = Path("/opt/localvibe/engine/bin/vllm")
FIELDS = {
    "portal",
    "agents",
    "bind",
    "management",
    "alias",
    "model",
    "quantization",
    "gpus",
    "memory_fraction",
    "context",
    "oidc",
}


def profile(path):
    from portal.edge import render
    from portal.store import MODELS

    cfg = json.loads(path.read_text(encoding="utf-8"))
    if set(cfg) != FIELDS:
        raise ValueError("Champs du profil")
    render(
        DATA / "nginx",
        cfg["portal"],
        cfg["agents"],
        bind=cfg["bind"],
        management=cfg["management"],
    )
    if (
        cfg["alias"] not in MODELS
        or not re.fullmatch(r"/srv/localvibe/models/[a-zA-Z0-9_-]+", cfg["model"])
        or cfg["quantization"] not in ("auto", "awq", "gptq", "fp8")
        or not isinstance(cfg["gpus"], list)
        or len(cfg["gpus"]) not in (1, 2, 4, 8)
        or len(set(cfg["gpus"])) != len(cfg["gpus"])
        or any(type(i) is not int or not 0 <= i < 16 for i in cfg["gpus"])
        or type(cfg["memory_fraction"]) is not float
        or not 0.1 <= cfg["memory_fraction"] <= 0.9
        or type(cfg["context"]) is not int
        or not 512 <= cfg["context"] <= 32768
    ):
        raise ValueError("Profil moteur")
    oidc = cfg["oidc"]
    if oidc is not None:
        from portal.oidc import Provider

        if set(oidc) != {
            "issuer",
            "client_id",
            "authorize_path",
            "token_path",
            "jwks_path",
        }:
            raise ValueError("Profil OIDC")
        Provider(**oidc, client_secret="validation")
    return cfg


def engine_args(cfg):
    args = [
        str(VLLM),
        "serve",
        cfg["model"],
        "--served-model-name",
        cfg["alias"],
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
        "--tensor-parallel-size",
        str(len(cfg["gpus"])),
        "--gpu-memory-utilization",
        str(cfg["memory_fraction"]),
        "--max-model-len",
        str(cfg["context"]),
        "--disable-log-requests",
        "--disable-uvicorn-access-log",
    ]
    if cfg["quantization"] != "auto":
        args.extend(["--quantization", cfg["quantization"]])
    return args


def linux_lock():
    raw = (ROOT / "config/requirements-windows.lock").read_text(encoding="utf-8")
    lock, removed = re.subn(
        r"^pywin32==[^\n]+(?:\n    --hash=[^\n]+)+", "", raw, flags=re.MULTILINE
    )
    if removed != 1:
        raise ValueError("Verrou Linux")
    return lock


def command(args, *, env=None, timeout=60):
    return subprocess.run(
        args,
        env=env,
        timeout=timeout,
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )


def install(venv, wheelhouse):
    if not wheelhouse.is_dir() or venv.exists() or not venv.is_absolute():
        raise ValueError("Répertoire vierge et roues locales requis")
    if sys.version_info[:3] != (3, 12, 10):
        raise ValueError("Python 3.12.10 requis")
    command([sys.executable, "-m", "venv", str(venv)])
    lock = venv / "requirements-linux.txt"
    lock.write_text(linux_lock(), encoding="utf-8")
    python = str(venv / "bin/python")
    command(
        [
            python,
            "-m",
            "pip",
            "--isolated",
            "install",
            "--no-index",
            "--only-binary=:all:",
            "--find-links",
            str(wheelhouse),
            "--require-hashes",
            "-r",
            str(lock),
        ],
        timeout=600,
    )
    command([python, "-m", "pip", "check"])


def diagnose(cfg):
    errors = []
    if sys.platform != "linux" or platform.machine() != "x86_64":
        return ["Ubuntu x86_64 requis"]
    if (
        platform.freedesktop_os_release().get("VERSION_ID") != "24.04"
        or platform.freedesktop_os_release().get("ID") != "ubuntu"
    ):
        errors.append("Ubuntu 24.04")
    if sys.version_info[:3] != (3, 12, 10):
        errors.append("Python 3.12.10")
    memory = Path("/proc/meminfo").read_text().splitlines()
    if (
        int(next(row.split()[1] for row in memory if row.startswith("MemAvailable:")))
        < 4 * 1024**2
    ):
        errors.append("RAM disponible sous 4 Gio")
    if shutil.disk_usage(ROOT).free < 4 * 1024**3:
        errors.append("Espace disque sous 4 Gio")
    for item in (
        "systemctl",
        "nginx",
        "redis-server",
        "node",
        "nvidia-smi",
        "llmfit",
        str(VLLM),
        *(str(PG / name) for name in ("initdb", "postgres", "pg_dump", "pg_restore")),
    ):
        if not shutil.which(item):
            errors.append(item)
    if shutil.which("nvidia-smi"):
        try:
            gpu = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=index,memory.free",
                    "--format=csv,noheader,nounits",
                ],
                timeout=5,
                stderr=subprocess.DEVNULL,
            )
            available = {int(row.split(b",")[0]) for row in gpu.splitlines()}
            if not set(cfg["gpus"]) <= available:
                errors.append("GPU sélectionnés indisponibles")
        except (ValueError, subprocess.SubprocessError):
            errors.append("Diagnostic GPU")
    model = Path(cfg["model"])
    if (
        model.resolve() != model
        or not (model / "config.json").is_file()
        or not list(model.glob("*.safetensors"))
    ):
        errors.append("Modèle local incomplet")
    for port in PORTS:
        with socket.socket() as sock:
            try:
                sock.bind((cfg["bind"] if port == 443 else "127.0.0.1", port))
            except OSError:
                errors.append(f"Port indisponible {port}")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "operation",
        choices=["diagnostic", "install", "prepare"],
        nargs="?",
        default="diagnostic",
    )
    parser.add_argument(
        "--profile", type=Path, default=ROOT / "deploy/ubuntu/profile.example.json"
    )
    parser.add_argument("--venv", type=Path)
    parser.add_argument("--wheelhouse", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if sys.platform != "linux":
        raise SystemExit("Ubuntu requis")
    if args.operation == "install":
        if not args.venv or not args.wheelhouse:
            parser.error("Répertoires requis")
        install(args.venv, args.wheelhouse)
        return
    cfg = profile(args.profile)
    errors = diagnose(cfg)
    if errors:
        raise SystemExit("Prérequis manquants — " + ", ".join(errors))
    if args.operation == "prepare":
        from scripts.ubuntu_units import prepare

        if not args.output or not args.output.is_absolute():
            parser.error("Répertoire de sortie absolu requis")
        prepare(cfg, args.output)
    print("Diagnostic terminé. Aucun service démarré.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError, KeyError, TypeError):
        raise SystemExit(
            "Échec de préparation. Vérifier les prérequis et le profil."
        ) from None
