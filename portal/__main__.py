"""Lancement local. Le portail ne démarre aucun autre service."""
import socket
from pathlib import Path

import uvicorn

from .app import create_app
from .keys import recover_after_restart
from .store import Store

if __name__ == "__main__":
    store = Store(Path("artifacts/portal/demo.sqlite3"))
    if not store.path.is_file():
        raise SystemExit("Exécutez python -m portal.bootstrap avant le premier démarrage.")
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 8765))
        app = create_app(store)
        recover_after_restart(store)
        server = uvicorn.Server(uvicorn.Config(app, proxy_headers=False, access_log=False, server_header=False))
        server.run(sockets=[listener])
