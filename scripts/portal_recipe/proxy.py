"""Processus dédié. Ce point d'entrée ne transmet que les requêtes de recette."""

import asyncio
import logging
import os
import sys
from pathlib import Path

from scripts.portal_runtime import coordinated_worker, protected_worker


def run():
    import uvicorn
    from litellm.proxy.proxy_server import app

    proof = os.environ.pop("TRIAL_CHANNEL").encode()
    stop = Path(os.environ.pop("TRIAL_STOP"))
    quotas = os.environ.pop("TRIAL_QUOTAS", "") == "1"
    port = int(os.environ.pop("TRIAL_PORT", "4101"))
    if port not in (4101, 4104):
        raise RuntimeError("port")
    coordination = None
    if os.environ.pop("TRIAL_REDIS_MODE", "") == "1":
        filtered, coordination = coordinated_worker(app, proof)
    else:
        filtered = protected_worker(app, proof, quotas=quotas)

    class Server(uvicorn.Server):
        async def on_tick(self, counter):
            return stop.exists() or await super().on_tick(counter)

    server = Server(
        uvicorn.Config(
            filtered,
            host="127.0.0.1",
            port=port,
            ws="none",
            proxy_headers=False,
            access_log=False,
            log_config=None,
            timeout_graceful_shutdown=10,
            loop="asyncio",
        )
    )
    try:
        server.run()
    finally:
        if coordination:
            coordination.close()
    if not server.started:
        raise RuntimeError


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    with open(os.devnull, "w", encoding="utf-8") as sink:
        sys.stdout = sys.stderr = sink
        if sys.platform == "win32":
            asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        run()
