"""Vérifications IAM locales. Les identités éphémères restent hors des artefacts."""
import sys
import time
from contextlib import ExitStack, contextmanager
from pathlib import Path
from uuid import uuid4

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchmarks.load.load_runner import SCENARIOS
from scripts.check_gateway import CHAT, TEST, request
from scripts.diagnose_agents import MODEL, exclusive_run, memory
from scripts.iam import issue, revoke
from scripts.vault import STATE, save


@contextmanager
def temporary(rpm, tpm):
    alias = "phase9-" + uuid4().hex
    key = issue(alias, MODEL, rpm, tpm, duration="30m")
    file = STATE / (alias + ".secret")
    try:
        save(alias, key)
        if request("/v1/models", key)[0] != 200:
            raise RuntimeError("Clé refusée")
        yield key
    finally:
        revoke(key)
        if request("/v1/models", key)[0] not in (401, 403):
            raise RuntimeError("Révocation non confirmée")
        file.unlink(missing_ok=True)
        print("Révocation vérifiée", flush=True)


def probe(label, path, key=None, body=None, expected=401):
    if memory() < 2048:
        raise MemoryError
    start = time.monotonic()
    status, _, _ = request(path, key, body)
    print(label, status, round(time.monotonic() - start, 3), flush=True)
    if status != expected:
        raise RuntimeError("Échec du contrôle IAM")
    return status


def check():
    cfg = SCENARIOS["quotas"]
    with exclusive_run(), ExitStack() as stack:
        if memory() < 3072:
            raise MemoryError
        a, b = [stack.enter_context(temporary(cfg["rpm"], cfg["tpm"])) for _ in range(2)]
        tpm = stack.enter_context(temporary(cfg["probe_rpm"], cfg["probe_tpm"]))
        for label, key in [("absente", None), ("invalide", "sk-invalid")]:
            probe(label, CHAT, key, TEST)
            probe("métriques " + label, "/metrics", key)
        probe("métriques virtuelles", "/metrics", a)
        probe("modèle interdit", CHAT, a, dict(TEST, model="local-qwen-4b"), 403)
        for path in ("/key/generate", "/key/delete", "/key/update"):
            probe(path, path, a, {})
        probe("TPM", CHAT, tpm, TEST, 429)
        origin = time.monotonic()
        probe("A autorisé", CHAT, a, TEST, 200)
        probe("A RPM", CHAT, a, TEST, 429)
        probe("B indépendant", CHAT, b, TEST, 200)
        probe("B RPM", CHAT, b, TEST, 429)
        for offset in (30, cfg["window_s"] + 2):
            time.sleep(max(0, origin + offset - time.monotonic()))
            probe(f"A à {time.monotonic() - origin:.2f} s", CHAT, a, TEST, 429 if offset == 30 else 200)
        probe("TPM après fenêtre", CHAT, tpm, TEST, 429)
    probe("A révoqué", CHAT, a, TEST)


if __name__ == "__main__":
    try:
        check()
    except (Exception, KeyboardInterrupt) as exc:
        sys.exit(type(exc).__name__)
