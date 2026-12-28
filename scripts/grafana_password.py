"""Choisir un mot de passe pour l’interface, sans afficher le secret initial."""
import getpass
import sys
import warnings

import httpx

from vault import STATE, read, save


def change():
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise PermissionError
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        value = getpass.getpass("Nouveau mot de passe Grafana (16 caractères minimum) ")
        if len(value) < 16 or value != getpass.getpass("Confirmation "):
            raise ValueError
    current = read("grafana-admin")
    pending = STATE / "grafana-next.secret"
    save("grafana-next", value)
    with httpx.Client(base_url="http://127.0.0.1:3000", trust_env=False, timeout=10) as client:
        body = {"oldPassword": current, "newPassword": value, "confirmNew": value}
        client.put("/api/user/password", auth=("admin", current), json=body).raise_for_status()
        client.get("/api/user", auth=("admin", value)).raise_for_status()
    pending.replace(STATE / "grafana-admin.secret")


if __name__ == "__main__":
    try:
        change()
        print("Mot de passe Grafana mis à jour et protégé par DPAPI.")
    except Exception:
        sys.exit("Changement non confirmé. Vérifier la copie DPAPI en attente avant toute nouvelle tentative.")
