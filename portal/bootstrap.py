"""Initialisation explicite des comptes fictifs, sans mot de passe par défaut."""
import getpass
import time
from pathlib import Path

from .gateway import SimulatedGateway
from .store import MODELS, Store, add_user

DEMO = (
    ("camille", "Camille Martin", "student", MODELS),
    ("nora", "Nora Petit", "student", MODELS[:1]),
    ("admin", "Alex Robin", "admin", ()),
)


def seed(store, passwords):
    store.initialize()
    SimulatedGateway(store)
    with store.transaction() as db:
        if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
            raise SystemExit("Comptes déjà initialisés.")
        for login, name, role, models in DEMO:
            uid = add_user(db, login, name, role, passwords[login], models)
            if role == "student":
                seed_history(db, uid, models)


def seed_history(db, uid, models):
    """Jeu fictif explicitement étiqueté dans les deux tableaux de bord."""
    today = int(time.time()) // 86400 * 86400
    for offset, count in enumerate((12, 21, 17, 32, 24, 39, 28)):
        for i in range(count):
            at = today - (6 - offset) * 86400
            model = models[i % len(models)]
            db.execute("INSERT INTO usage VALUES (?,?,?,?,?,?)",
                       (uid, at, model, 120 + 9 * i, 50 + 4 * i, 200))
        if offset in (2, 5):
            db.execute("INSERT INTO usage VALUES (?,?,?,?,?,?)", (uid, at, models[0], 0, 0, 429))


if __name__ == "__main__":
    passwords = {}
    for login, *_ in DEMO:
        password = getpass.getpass(f"Mot de passe de démonstration pour {login} (16 caractères minimum) : ")
        if len(password) < 16 or len(password) > 128 or password in passwords.values():
            raise SystemExit("Choisissez des mots de passe distincts de 16 à 128 caractères.")
        passwords[login] = password
    seed(Store(Path("artifacts/portal/demo.sqlite3")), passwords)
    print("Comptes de démonstration initialisés.")
