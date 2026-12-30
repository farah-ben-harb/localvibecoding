"""Initialisation explicite des comptes fictifs, sans mot de passe par défaut."""
import getpass
from pathlib import Path

from .store import MODELS, Store, add_user

DEMO = (
    ("camille", "Camille Martin", "student", MODELS),
    ("nora", "Nora Petit", "student", MODELS[:1]),
    ("admin", "Alex Robin", "admin", ()),
)


def seed(store, passwords):
    store.initialize()
    with store.transaction() as db:
        if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            raise SystemExit("Comptes déjà initialisés.")
        for login, name, role, models in DEMO:
            add_user(db, login, name, role, passwords[login], models)


if __name__ == "__main__":
    passwords = {}
    for login, *_ in DEMO:
        password = getpass.getpass(f"Mot de passe de démonstration pour {login} (16 caractères minimum) : ")
        if len(password) < 16 or len(password) > 128 or password in passwords.values():
            raise SystemExit("Choisissez des mots de passe distincts de 16 à 128 caractères.")
        passwords[login] = password
    seed(Store(Path("artifacts/portal/demo.sqlite3")), passwords)
    print("Comptes de démonstration initialisés.")
