"""Téléchargements vérifiés et bornés, réservés au runner GitHub éphémère."""

import base64
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import psutil

CLIENTS = Path("artifacts/clients")
REGISTRY = "https://registry.ollama.ai/v2/library/qwen3"
MANIFEST = "8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7"
MODEL_BYTES = 1359293444
OLLAMA_VERSION = "0.18.3"
OLLAMA_DIGEST = "7b3fb22f2e01a17f03ec0ac88a0b070ee2d7481030e735337ac8c02b84b5e66e"
PACKAGES = {
    "claude": (
        "@anthropic-ai/claude-code-linux-x64",
        "2.1.113",
        "C2evSiNGVGKlCOxNYk4t/DMFGWApnzwiTKfcMD7MzIU5G8JxSIRz7NylAPq0Dyt16wlNj2Vug2aY0VyrGaDueg==",
    ),
    "opencode": (
        "@opencode/cli-linux-x64",
        "2.6.3",
        "pho2iWSpTXJkGqN8Ink1x5U3s2nQ7e1sMNoLEvB7N/KgmFYuoBPkRsu/oj6w5QvzwlRjuBmAymRef/fxQzJWhA==",
    ),
}


def resources():
    free = psutil.virtual_memory().available
    disk = shutil.disk_usage(".").free
    print("RAM et disque disponibles (Mio)", free // 2**20, disk // 2**20, flush=True)
    if free < 8 * 2**30 or disk < 9 * 2**30:
        raise ValueError("ressources insuffisantes")


def fetch(url, dest, length, digest, algorithm="sha256"):
    subprocess.run(
        [
            "curl",
            "-q",
            "--fail",
            "--silent",
            "--location",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--max-redirs",
            "5",
            "--connect-timeout",
            "15",
            "--max-time",
            "300",
            "--retry",
            "2",
            "--retry-max-time",
            "360",
            "--max-filesize",
            str(length),
            "--output",
            str(dest),
            url,
        ],
        check=True,
        timeout=390,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    with dest.open("rb") as f:
        actual = hashlib.file_digest(f, algorithm).hexdigest()
    if actual != digest or dest.stat().st_size > length:
        raise ValueError("empreinte ou taille invalide")


def install_client(name, package, version, integrity):
    archive = CLIENTS / (name + ".tgz")
    url = (
        f"https://registry.npmjs.org/{package}/-/{package.split('/')[-1]}-{version}.tgz"
    )
    fetch(url, archive, 350 * 2**20, base64.b64decode(integrity).hex(), "sha512")
    with tarfile.open(archive, "r:gz") as tar:
        files = [
            member
            for member in tar
            if member.isfile() and Path(member.name).name == name
        ]
        if len(files) != 1 or files[0].size > 350 * 2**20:
            raise ValueError("binaire absent ou ambigu")
        with tar.extractfile(files[0]) as src, (CLIENTS / name).open("xb") as dest:
            shutil.copyfileobj(src, dest)
    (CLIENTS / name).chmod(0o700)
    archive.unlink()
    print("Paquet vérifié", package, version, flush=True)


def install_ollama():
    archive = CLIENTS / "ollama.tar.zst"
    url = f"https://github.com/ollama/ollama/releases/download/v{OLLAMA_VERSION}/ollama-linux-amd64.tar.zst"
    fetch(url, archive, 2032831052, OLLAMA_DIGEST)
    subprocess.run(
        [
            "tar",
            "--zstd",
            "-xf",
            str(archive),
            "-C",
            str(CLIENTS),
            "--exclude=lib/ollama/cuda*",
            "--exclude=lib/ollama/vulkan*",
            "--exclude=lib/ollama/rocm*",
        ],
        check=True,
        timeout=150,
    )
    archive.unlink()
    print("Ollama vérifié", OLLAMA_VERSION, flush=True)


def layers(data):
    items = [data["config"], *data["layers"]]
    models = [
        item
        for item in items
        if item["mediaType"] == "application/vnd.ollama.image.model"
    ]
    if (
        len(items) != 5
        or len(models) != 1
        or models[0]["size"] != 1359279776
        or sum(item["size"] for item in items) != MODEL_BYTES
        or any(type(item["size"]) is not int or item["size"] <= 0 for item in items)
    ):
        raise ValueError("manifeste inattendu")
    return items


def install_model():
    root = CLIENTS / "models"
    manifest = root / "manifests/registry.ollama.ai/library/qwen3/1.7b"
    manifest.parent.mkdir(parents=True)
    (root / "blobs").mkdir()
    fetch(REGISTRY + "/manifests/1.7b", manifest, 8192, MANIFEST)
    items = layers(json.loads(manifest.read_bytes()))
    print("Manifeste vérifié", MANIFEST, MODEL_BYTES, "octets", flush=True)
    resources()
    for item in items:
        digest = item["digest"]
        dest = root / "blobs" / digest.replace(":", "-")
        fetch(
            REGISTRY + "/blobs/" + digest,
            dest,
            item["size"],
            digest.removeprefix("sha256:"),
        )
        if dest.stat().st_size != item["size"]:
            raise ValueError("taille de couche inattendue")
    print("Couches vérifiées", len(items), flush=True)


def main():
    if (
        sys.platform != "linux"
        or os.getuid() == 0
        or os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"
        or os.getenv("GITHUB_REF") != "refs/heads/feat/portal-litellm-integration"
    ):
        raise ValueError("runner dédié requis")
    resources()
    CLIENTS.mkdir(mode=0o700, parents=True)
    for name, spec in PACKAGES.items():
        print("Préparation", name, flush=True)
        install_client(name, *spec)
    print("Préparation Ollama", flush=True)
    install_ollama()
    print("Préparation Qwen3", flush=True)
    install_model()


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as error:
        print("Préparation interrompue", type(error).__name__)
        sys.exit(1)
