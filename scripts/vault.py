"""Secrets DPAPI liés au compte Windows courant."""
from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / ".gateway"


def save(name, value, replace=False):
    import win32crypt

    STATE.mkdir(exist_ok=True)
    path = STATE / (name + ".secret")
    encrypted = win32crypt.CryptProtectData(value.encode(), "LocalVibeCoding", None, None, None, 1)
    target = path.with_suffix(".pending") if replace else path
    with target.open("xb") as file:
        file.write(encrypted)
    if replace:
        target.replace(path)


def read(name, create=False):
    import win32crypt

    path = STATE / (name + ".secret")
    if create and not path.exists():
        save(name, secrets.token_hex(32))
    return win32crypt.CryptUnprotectData(path.read_bytes(), None, None, None, 1)[1].decode()


def database_url():
    return "postgresql://litellm_app:" + read("pg-app") + "@127.0.0.1:5432/litellm"
