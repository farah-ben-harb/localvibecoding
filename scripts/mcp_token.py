"""Provisionnement manuel du seul jeton GitHub dédié, dans un terminal interactif."""
import argparse
import getpass
import re
import sys
import warnings
from pathlib import Path

if __package__:
    from .vault import STATE, save
else:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.vault import STATE, save

from mcp_servers.github import TOKEN_NAME, TOKEN_PATTERN


def provision():
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise PermissionError
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        value = getpass.getpass("Jeton GitHub dédié, saisie masquée ")
    if not re.fullmatch(TOKEN_PATTERN, value):
        raise ValueError
    save(TOKEN_NAME, value)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["store", "forget"])
    args = parser.parse_args()
    try:
        if args.action == "store":
            provision()
            print("Jeton protégé par DPAPI.")
        else:
            (STATE / (TOKEN_NAME + ".secret")).unlink(missing_ok=True)
            print("Copie locale supprimée.")
    except Exception:
        sys.exit("Opération refusée.")
