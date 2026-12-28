"""Administration locale des clés virtuelles. Les secrets restent en mémoire ou sous DPAPI."""
import argparse
import sys
import time
from uuid import uuid4

if __package__:
    from .check_gateway import CHAT, TEST, request, verify
    from .gateway import master_key
    from .vault import STATE, read, save
else:
    from check_gateway import CHAT, TEST, request, verify
    from gateway import master_key
    from vault import STATE, read, save

PROFILES = {
    "opencode": ("local-qwen-1.7b", 6, 2048),
    "claude-code": ("local-qwen-4b", 2, 1024),
}


def issue(alias, model, rpm, tpm, duration=None):
    settings = {"key_alias": alias, "models": [model], "rpm_limit": rpm,
                "tpm_limit": tpm, "max_parallel_requests": 1}
    if duration:
        settings["duration"] = duration
    result = verify("/key/generate", "Création", master_key(), settings)
    return result["key"]


def revoke(key):
    verify("/key/delete", "Révocation", master_key(), {"keys": [key]})


def quota(alias, limit):
    flag = STATE / "quota-maintenance"
    flag.touch(exist_ok=False)
    try:
        verify("/key/update", "Quota TPM", master_key(), {"key": read(alias), "tpm_limit": limit})
    finally:
        flag.unlink()


def manage(action, alias):
    path = STATE / (alias + ".secret")
    if action == "create":
        if path.exists():
            raise FileExistsError
        key = issue(alias, *PROFILES[alias])
        try:
            save(alias, key)
        except Exception:
            revoke(key)
            raise
    elif action == "rotate":
        old = read(alias)
        previous = STATE / (alias + "-previous.secret")
        if previous.exists():
            raise RuntimeError("Rotation précédente à vérifier")
        # La régénération native est réservée à l’édition Enterprise.
        new = issue(alias + "-" + uuid4().hex[:8], *PROFILES[alias])
        try:
            save(alias + "-previous", old)
            save(alias, new, replace=True)
        except Exception:
            revoke(new)
            raise
        # Conserver une copie chiffrée pour une reprise en cas d’échec de révocation.
        revoke(old)
        verify(CHAT, "Ancienne clé", old, TEST, (401, 403))
        previous.unlink()
        verify("/v1/models", "Nouvelle clé", new)
    else:
        revoke(read(alias))
        path.unlink()


def validate():
    alias = "test-" + uuid4().hex
    key = issue(alias, "local-qwen-1.7b", 1, 2048)
    try:
        verify("/key/generate", "Administration refusée", key, {}, (401, 403))
        verify(CHAT, "Modèle interdit", key, dict(TEST, model="local-qwen-4b"), (401, 403))
        verify(CHAT, "Appel autorisé", key, TEST)
        verify(CHAT, "Quota RPM", key, TEST, (429,))
    finally:
        revoke(key)
    verify(CHAT, "Clé révoquée", key, TEST, (401, 403))
    key = issue(alias + "-tpm", "local-qwen-1.7b", 10, 1)
    try:
        for attempt in range(3):
            status, _, _ = request(CHAT, key, TEST)
            print("TPM", attempt + 1, status, flush=True)
            if status == 429:
                break
            if status != 200:
                raise RuntimeError("Réponse inattendue")
            time.sleep(1)
    finally:
        revoke(key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["create", "rotate", "revoke", "validate", "raise-tpm", "restore-tpm"])
    parser.add_argument("alias", choices=PROFILES, nargs="?")
    args = parser.parse_args()
    try:
        if args.action == "validate":
            validate()
        elif args.action in ("raise-tpm", "restore-tpm"):
            quota(args.alias, 8192 if args.action == "raise-tpm" else PROFILES[args.alias][2])
        else:
            manage(args.action, args.alias)
    except Exception as error:
        print(type(error).__name__, file=sys.stderr)
        sys.exit(1)
