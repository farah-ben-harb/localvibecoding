"""Configuration Nginx pour deux origines HTTPS administrées côté serveur."""

import ipaddress
import re
from pathlib import Path

PORTAL_HOST = "portail.lab.test"
AGENT_HOST = "agents.lab.test"
DNS = r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{0,61}[a-z0-9]"
UID = "[a-f0-9]{32}"
ALIAS = "portal-" + UID
PORTAL_ROUTES = {
    "GET": (
        "/",
        "/assets/portal.css",
        "/assets/portal.js",
        "/api/models",
        "/api/session",
        "/api/status",
        "/api/oidc/start",
        "/api/oidc/callback",
        "/api/dashboard",
        "/api/keys",
        "/api/admin/audit",
    ),
    "POST": (
        "/api/login",
        "/api/logout",
        "/api/keys",
        "/api/wizard/check",
        "/api/wizard/configure",
        "/api/admin/users",
        f"/api/admin/users/{UID}/disable",
        f"/api/admin/users/{UID}/sync",
        f"/api/keys/{ALIAS}/rotate",
        f"/api/keys/{ALIAS}/revoke",
        f"/api/keys/{ALIAS}/reconcile",
    ),
    "PUT": ("/api/admin/profile", f"/api/admin/users/{UID}"),
}
AGENT_ROUTES = {
    "GET": ("/v1/models",),
    "POST": ("/v1/messages", "/v1/messages?beta=true", "/v1/chat/completions"),
}


def validate_hosts(portal, agents):
    if portal == agents or not all(
        re.fullmatch(DNS, name) for name in (portal, agents)
    ):
        raise ValueError("Deux noms DNS distincts requis")


def routes(name, rules):
    result = []
    for method, paths in rules.items():
        for path in paths:
            pattern = path.replace(".", r"\.").replace("?", r"\?")
            if path == "/api/oidc/callback":
                pattern += r"\?(?:code=[A-Za-z0-9._~%-]+&state=[A-Za-z0-9_-]+|state=[A-Za-z0-9_-]+&code=[A-Za-z0-9._~%-]+)"
            result.append(f'    "~^{method}:{pattern}$" 1;')
    return (
        'map "$request_method:$request_uri" $' + name + "_allowed {\n"
        "    default 0;\n" + "\n".join(result) + "\n}\n"
    )


def render(
    directory,
    portal=PORTAL_HOST,
    agents=AGENT_HOST,
    *,
    bind="127.0.0.1",
    management="127.0.0.1/32",
):
    validate_hosts(portal, agents)
    root = Path(directory).resolve().as_posix()
    if not re.fullmatch(r"/[a-zA-Z0-9_./-]+", root):
        raise ValueError("Répertoire Nginx invalide")
    bind = ipaddress.IPv4Address(bind)
    management = ipaddress.IPv4Network(management)
    if bind.is_unspecified or management.prefixlen == 0:
        raise ValueError("Réseau de gestion explicite requis")
    template = (
        Path(__file__).resolve().parents[1] / "config/nginx/portal.conf"
    ).read_text(encoding="utf-8")
    fields = {
        "root": root,
        "portal": portal,
        "agents": agents,
        "bind": str(bind),
        "management": str(management),
        "routes": routes("portal", PORTAL_ROUTES) + routes("agents", AGENT_ROUTES),
    }
    for name, value in fields.items():
        template = template.replace("@" + name + "@", value)
    return template
