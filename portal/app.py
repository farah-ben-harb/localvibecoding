from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import auth, catalog, dashboard, identities, keys, wizard
from .gateway import SimulatedGateway
from .litellm import LiteLLMClient

ORIGIN = "http://127.0.0.1:8765"


def create_app(store, origin=ORIGIN, gateway=None, *, oidc=None, engine=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    if gateway is not None and not isinstance(gateway, (LiteLLMClient, SimulatedGateway)):
        raise ValueError("Passerelle inconnue.")
    mode = "litellm" if isinstance(gateway, LiteLLMClient) else "simulation"
    if mode == "litellm" and gateway.source == "litellm" and not origin.startswith("https://"):
        raise ValueError("Origine HTTPS obligatoire pour le portail connecté.")
    if mode == "litellm" and getattr(gateway, "portal_origin", origin) != origin:
        raise ValueError("Origine publique incohérente.")
    store.initialize(mode)
    keys.initialize(store)
    app.state.store = store
    app.state.mode = mode
    app.state.gateway = SimulatedGateway(store) if gateway is None else gateway
    app.state.secure = origin.startswith("https://")
    app.state.oidc = oidc
    app.state.engine = engine
    app.state.models = (engine["alias"],) if engine else catalog.MODELS
    if oidc is not None:
        from . import oidc as sso

        if not app.state.secure or not isinstance(oidc, sso.Provider):
            raise ValueError("OIDC exige HTTPS et un fournisseur configuré.")
        app.state.callback = origin + "/api/oidc/callback"
        with store.transaction() as db:
            db.executescript(sso.SCHEMA)
        app.include_router(sso.router)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        headers = request.headers
        if headers.get("host") != origin.split("://")[1] or (
            headers.get("origin", origin) != origin
            or (headers.get("sec-fetch-site") == "cross-site" and not (
                oidc is not None and request.method == "GET" and request.url.path == "/api/oidc/callback"
            ))
        ):
            return JSONResponse({"detail": "Origine refusée."}, 403)
        if request.method not in ("GET", "HEAD"):
            if (
                headers.get("origin") != origin
                or headers.get("content-type") != "application/json"
            ):
                return JSONResponse({"detail": "Requête refusée."}, 403)
            size = headers.get("content-length", "")
            if (
                not size.isascii()
                or not size.isdigit()
                or len(size) > 5
                or int(size) > 8192
            ):
                return JSONResponse({"detail": "Taille invalide."}, 413)
        response = await call_next(request)
        response.headers.update(
            {
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Cross-Origin-Resource-Policy": "same-origin",
                "Content-Security-Policy": "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
                "form-action 'self'; object-src 'none'",
            }
        )
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return JSONResponse({"detail": "Données invalides."}, 422)

    web = Path(__file__).parent / "web"
    app.mount("/assets", StaticFiles(directory=web), name="assets")

    @app.get("/")
    def home():
        return FileResponse(web / "index.html")

    @app.get("/api/status")
    def status():
        return {"mode": mode, "oidc": oidc is not None}

    @app.get("/health")
    def health():
        return {"mode": mode}

    app.include_router(auth.router)
    app.include_router(catalog.router)
    app.include_router(keys.router)
    app.include_router(identities.router)
    app.include_router(wizard.router)
    app.include_router(dashboard.router)
    return app
