"""Lancement local. Le portail ne démarre aucun autre service."""
from pathlib import Path

import uvicorn

from .app import create_app
from .store import Store

if __name__ == "__main__":
    store = Store(Path("artifacts/portal/demo.sqlite3"))
    if not store.path.is_file():
        raise SystemExit("Exécutez python -m portal.bootstrap avant le premier démarrage.")
    uvicorn.run(create_app(store), host="127.0.0.1", port=8765, proxy_headers=False,
                access_log=False, server_header=False, workers=1)
