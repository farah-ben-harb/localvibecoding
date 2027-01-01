"""Point d'entrée systemd des services privés. Les secrets viennent uniquement de LoadCredential."""

import hashlib
import logging
import os
import re
import secrets
import sys
from pathlib import Path

import httpx
import uvicorn
from starlette.requests import Request
from starlette.responses import Response

from portal.app import create_app
from portal.keys import recover_after_restart
from portal.litellm import ROUTES, LiteLLMClient
from portal.oidc import Provider, bind
from portal.store import Store, add_user
from scripts import portal_runtime
from scripts.portal_recipe.channels import valid_fields
from scripts.portal_recipe.coordination import configuration
from scripts.ubuntu import DATA, SITE, engine_args, profile


def credential(name):
    return Path(os.environ["CREDENTIALS_DIRECTORY"]) / name


def secret(name):
    value = credential(name).read_text(encoding="utf-8").removesuffix("\n")
    if not re.fullmatch(r"[a-zA-Z0-9._~-]{32,512}", value):
        raise ValueError("Format de secret")
    return value


def environment():
    return {
        "PORTAL_CHANNEL": secret("channel"),
        "PORTAL_REDIS_CA": str(credential("redis-ca.crt")),
        "PORTAL_REDIS_PASSWORD": secret("redis-password"),
        "PORTAL_REDIS_MARKER": secret("marker"),
    }


def database():
    return (
        "postgresql://portal_app:"
        + secret("database")
        + "@127.0.0.1:55433/portal?connection_limit=3"
    )


def worker_env():
    cache = Path(sys.prefix) / "prisma"
    return {
        **environment(),
        "DATABASE_URL": database(),
        "LITELLM_MASTER_KEY": secret("master"),
        "LITELLM_SALT_KEY": secret("salt"),
        "CONFIG_FILE_PATH": str(SITE / "litellm.yaml"),
        "PORTAL_ENGINE_TOKEN": secret("engine-token"),
        "LITELLM_LOCAL_MODEL_COST_MAP": "true",
        "LITELLM_TELEMETRY": "False",
        "PRISMA_CLIENT_ENGINE_TYPE": "binary",
        "PRISMA_QUERY_ENGINE_BINARY": str(
            cache / "node_modules/prisma/query-engine-debian-openssl-3.0.x"
        ),
        "PRISMA_GENERATE_SKIP_AUTOINSTALL": "true",
    }


class Admin:
    def __init__(self, *, service, master, proof):
        self.service = service
        self.master = master
        self.proof = proof

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return
        req = Request(scope, receive)
        auth = req.headers.getlist("authorization")
        if (
            scope["client"][0] != "127.0.0.1"
            or (req.method, req.url.path) not in ROUTES
            or len(auth) != 1
            or not secrets.compare_digest(
                auth[0].encode(), ("Bearer " + self.service).encode()
            )
        ):
            return await Response(status_code=403)(scope, receive, send)
        try:
            if req.method == "GET":
                if len(req.query_params.multi_items()) != len(req.query_params):
                    raise ValueError("Paramètre dupliqué")
                fields = dict(req.query_params)
            else:
                if req.url.query or int(
                    req.headers.get("content-length", "0")
                ) not in range(1, 65537):
                    raise ValueError("Taille")
                fields = await req.json()
            if not valid_fields(req.url.path, fields):
                raise ValueError("Champs")
            options = {"params": fields} if req.method == "GET" else {"json": fields}
            async with httpx.AsyncClient(
                base_url=portal_runtime.WORKER,
                timeout=5,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                result = await client.request(
                    req.method,
                    req.url.path,
                    **options,
                    headers={
                        "Authorization": "Bearer " + self.master,
                        "x-trial-channel": self.proof,
                    },
                )
            if result.status_code != 200:
                return await Response(status_code=result.status_code)(
                    scope, receive, send
                )
            if any(
                value.encode() in result.content
                for value in (self.master, self.service, self.proof)
            ):
                raise ValueError("Réponse sensible")
            return await Response(
                result.content,
                media_type="application/json",
                headers={"Cache-Control": "no-store"},
            )(scope, receive, send)
        except (ValueError, KeyError, TypeError, httpx.HTTPError):
            return await Response(status_code=502)(scope, receive, send)


def portal(cfg):
    gateway = LiteLLMClient(
        secret("service"),
        ca_file=credential("loopback.crt"),
        public_hosts=(cfg["portal"], cfg["agents"]),
    )
    oidc = (
        Provider(**cfg["oidc"], client_secret=secret("oidc-secret"))
        if cfg["oidc"]
        else None
    )
    store = Store(DATA / "portal/portal.sqlite")
    app = create_app(
        store, origin=gateway.portal_origin, gateway=gateway, oidc=oidc, engine=cfg
    )
    recover_after_restart(store)
    return app


def provision(cfg):
    """Entrée standard privée, hors ligne. Première identité, sans mot de passe transmis."""
    app = portal(cfg)
    if not app.state.oidc:
        raise ValueError("OIDC requis")
    subject = sys.stdin.readline(513).rstrip("\n")
    if not subject or len(subject) > 255:
        raise ValueError("Sujet invalide")
    with app.state.store.transaction() as db:
        if len(sys.argv) == 3:
            owner = sys.argv[2]
            if not db.execute(
                "SELECT id FROM users WHERE id=? AND enabled=1", (owner,)
            ).fetchone():
                raise ValueError("Compte absent")
        else:
            if db.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
                raise ValueError("Initialisation déjà effectuée")
            owner = add_user(
                db, "admin", "Administration", "admin", secrets.token_urlsafe(48), ()
            )
        bind(db, app.state.oidc, subject, owner)


def redis_config():
    password = hashlib.sha256(secret("redis-password").encode()).hexdigest()
    config = configuration(DATA / "redis", password)
    for name in ("redis.crt", "redis.key", "ca.crt"):
        target = "redis-ca.crt" if name == "ca.crt" else name
        config = config.replace(str(DATA / "redis" / name), str(credential(target)))
    return config


def redis_server():
    path = Path("/run/lv-redis/redis.conf")
    path.write_text(redis_config(), encoding="utf-8")
    os.execv("/usr/bin/redis-server", ["redis-server", str(path)])


def engine(cfg):
    args = engine_args(cfg)
    os.environ.update(
        {
            "CUDA_VISIBLE_DEVICES": ",".join(map(str, cfg["gpus"])),
            "VLLM_API_KEY": secret("engine-token"),
            "VLLM_NO_USAGE_STATS": "1",
            "HF_HUB_OFFLINE": "1",
            "TRANSFORMERS_OFFLINE": "1",
            "VLLM_HOST_IP": "127.0.0.1",
        }
    )
    os.execv(args[0], args)


def run(name, cfg):
    if name == "redis":
        redis_server()
    elif name == "engine":
        engine(cfg)
    elif name == "monitor":
        from monitoring.portal_metrics import run as monitor

        os.environ.update(
            environment(),
            PORTAL_HOST=cfg["portal"],
            AGENT_HOST=cfg["agents"],
            PORTAL_CA=str(credential("public-ca.crt")),
            PORTAL_VLLM="1",
        )
        monitor()
    elif name in ("worker", "agents"):
        if name == "worker":
            os.environ.update(worker_env())
        else:
            os.environ.update(
                PORTAL_CHANNEL=secret("channel"),
                PORTAL_METRICS="1",
                PORTAL_METRICS_LOG="1",
            )
        portal_runtime.run(vllm=cfg["alias"])
    elif name == "provision":
        provision(cfg)
    elif name in ("portal", "admin"):
        app = (
            portal(cfg)
            if name == "portal"
            else Admin(
                service=secret("service"),
                master=secret("master"),
                proof=secret("channel"),
            )
        )
        uvicorn.run(
            app,
            host="127.0.0.1",
            port=8766 if name == "portal" else 4102,
            ssl_certfile=str(credential("loopback.crt")),
            ssl_keyfile=str(credential("loopback.key")),
            access_log=False,
            proxy_headers=False,
            ws="none",
            lifespan="off",
        )
    else:
        raise ValueError("Service inconnu")


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    os.umask(0o077)
    with open(os.devnull, "w", encoding="utf-8") as sink:
        sys.stdout = sys.stderr = sink
        try:
            run(sys.argv[1], profile(SITE / "profile.json"))
        except Exception:  # noqa: BLE001 - les erreurs de dépendances peuvent contenir des secrets
            raise SystemExit(1) from None
