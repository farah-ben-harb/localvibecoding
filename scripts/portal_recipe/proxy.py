"""Processus dédié. Ce point d'entrée ne transmet que les requêtes de recette."""

import asyncio
import hmac
import logging
import os
import sys
from pathlib import Path

from starlette.responses import Response

from portal.litellm import ROUTES

from .fixture import ROUTES as QUOTA_ROUTES


def permitted(scope, proof, *, quotas=False):
    if scope["type"] == "lifespan":
        return True
    if (
        scope["type"] != "http"
        or not scope.get("client")
        or scope["client"][0] != "127.0.0.1"
    ):
        return False
    route = (scope["method"], scope["path"])
    if (
        route not in ROUTES
        and route
        not in (
            ("GET", "/v1/models"),
            ("GET", "/health/liveliness"),
        )
        and not (quotas and route in QUOTA_ROUTES)
    ):
        return False
    headers = [v for k, v in scope["headers"] if k == b"x-trial-channel"]
    return len(headers) == 1 and hmac.compare_digest(headers[0], proof)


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
    if "TRIAL_REDIS_PASSWORD" in os.environ:
        from .coordination import connection, probe

        coordination = connection(
            os.environ["TRIAL_REDIS_CA"], os.environ["TRIAL_REDIS_PASSWORD"]
        )
        marker = os.environ.pop("TRIAL_REDIS_MARKER")
        if not probe(coordination, marker):
            raise RuntimeError("coordination")

    async def filtered(scope, receive, send):
        if not permitted(scope, proof, quotas=quotas):
            return await Response(status_code=403)(scope, receive, send)
        if scope["type"] == "http":
            if (
                coordination
                and (scope["method"], scope["path"]) in QUOTA_ROUTES
                and not await asyncio.to_thread(probe, coordination, marker)
            ):
                return await Response(status_code=503)(scope, receive, send)
            scope = {
                **scope,
                "headers": [
                    (k, v) for k, v in scope["headers"] if k != b"x-trial-channel"
                ],
            }
        return await app(scope, receive, send)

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
