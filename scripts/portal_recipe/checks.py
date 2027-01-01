"""Contrôles HTTP de recette. Ne conserver que les libellés, codes et compteurs."""

import secrets
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

import httpx

from portal.litellm import ADMIN_ORIGIN, AGENT_ORIGIN, identity
from portal.store import MODELS

from .channels import PORTAL, PROXY
from .cluster import Abort


def make_client(trial, origin, *, tls=False):
    verify = trial.gateway._tls if tls else True
    if getattr(trial, "edge", None) and origin in (
        trial.portal_origin,
        trial.gateway.agent_origin,
    ):
        verify = trial.edge.trust
    client = httpx.Client(
        base_url=origin,
        trust_env=False,
        verify=verify,
        timeout=8,
        follow_redirects=False,
    )
    trial.clients.append(client)
    return client


def verify(trial, label, response, expected):
    trial.guard.check()
    trial.record(label, response.status_code)
    if response.status_code not in expected:
        raise Abort(label)
    if any(secret.encode() in response.content for secret in trial.channels.secrets):
        raise Abort("secret en réponse " + label)
    return response


def login(trial, name):
    origin = getattr(trial, "portal_origin", PORTAL)
    client = make_client(trial, origin, tls=True)
    client.headers["origin"] = origin
    response = verify(
        trial,
        "Session " + name,
        client.post(
            "/api/login", json={"login": name, "password": trial.passwords[name]}
        ),
        (200,),
    )
    info = response.json()
    if (
        info["user"]["id"] != trial.users[name]
        or "Secure" not in response.headers["set-cookie"]
    ):
        raise Abort("session")
    client.headers["x-csrf-token"] = info["csrf"]
    return client


def operation():
    return {"id": secrets.token_hex(16)}


def issue(trial, client, label, path="/api/keys"):
    response = client.post(path, json=operation())
    trial.record(label, response.status_code)
    if response.status_code != 200:
        raise Abort(label)
    data = response.json()
    if (
        set(data) != {"alias", "secret", "expires"}
        or data["secret"] not in trial.channels.issued
        or response.headers.get("cache-control") != "no-store"
    ):
        raise Abort("réponse de génération")
    return data


def models(trial, agents, key, label, allowed=None):
    response = agents.get(
        "/v1/models", headers={"authorization": "Bearer " + key["secret"]}
    )
    verify(trial, label, response, (200,) if allowed else (401, 403))
    if allowed and {m["id"] for m in response.json()["data"]} != set(allowed):
        raise Abort("modèles non conformes " + label)


def transport(trial):
    trial.phase = "TLS et frontières"
    for origin in (PORTAL, ADMIN_ORIGIN):
        with httpx.Client(base_url=origin, trust_env=False, timeout=3) as client:
            try:
                client.get("/health")
            except httpx.ConnectError as error:
                if "CERTIFICATE_VERIFY_FAILED" not in str(error):
                    raise Abort("cause de refus TLS")
                trial.record("Certificat inconnu refusé", 1)
            else:
                raise Abort("certificat non approuvé accepté")
    portal = make_client(trial, PORTAL, tls=True)
    health = verify(trial, "HTTPS portail", portal.get("/health"), (200,))
    if health.json() != {"mode": "litellm"}:
        raise Abort("mode du portail")
    admin = make_client(trial, ADMIN_ORIGIN, tls=True)
    verify(trial, "Canal privé sans titre", admin.get("/v2/user/info"), (403,))
    verify(trial, "Canal privé hors périmètre", admin.get("/v1/models"), (403,))
    direct = make_client(trial, PROXY)
    verify(trial, "Accès direct au proxy", direct.get("/v1/models"), (403,))
    agents = make_client(trial, AGENT_ORIGIN)
    verify(trial, "Administration depuis les agents", agents.get("/key/list"), (403,))
    verify(trial, "Portail sans session", portal.get("/api/dashboard"), (401,))
    return agents


def identity_checks(trial, admin, alpha, beta):
    trial.phase = "identités"
    for name in ("alpha", "beta"):
        uid = trial.users[name]
        path = f"/api/admin/users/{uid}/sync"
        verify(trial, "Synchronisation " + name, admin.post(path, json={}), (200,))
        if trial.gateway._list({"user_id": identity(uid)}):
            raise Abort("création de clé implicite")
        if name == "beta":
            verify(trial, "Refus étudiant", alpha.post(path, json={}), (403,))
    uid = trial.users["beta"]
    settings = {
        "enabled": True,
        "models": list(MODELS[:1]),
        "quota": {"rpm": 3, "tpm": 1024},
    }
    verify(
        trial,
        "Mise à jour des quotas",
        admin.put(f"/api/admin/users/{uid}", json=settings),
        (200,),
    )
    verify(
        trial,
        "Synchronisation du profil",
        admin.post(f"/api/admin/users/{uid}/sync", json={}),
        (200,),
    )
    for name, client in (("alpha", alpha), ("beta", beta)):
        user = client.get("/api/session").json()["user"]
        trial.gateway.confirm_identity(user)
        trial.record("Droits relus " + name, 200)
    verify(
        trial,
        "Émission administrateur",
        admin.post("/api/keys", json=operation()),
        (403,),
    )


def exercise(trial):
    agents = transport(trial)
    admin, alpha, beta = [login(trial, name) for name in ("admin", "alpha", "beta")]
    identity_checks(trial, admin, alpha, beta)
    trial.phase = "émission"
    a = issue(trial, alpha, "Clé A")
    b = issue(trial, beta, "Clé B")
    models(trial, agents, a, "Modèles A", MODELS)
    models(trial, agents, b, "Modèles B", MODELS[:1])
    verify(
        trial,
        "Clé étrangère",
        beta.post(f"/api/keys/{a['alias']}/revoke", json=operation()),
        (403,),
    )
    verify(trial, "Deuxième clé", alpha.post("/api/keys", json=operation()), (409,))
    listing = verify(trial, "Liste B", beta.get("/api/keys"), (200,)).json()
    if [row["alias"] for row in listing] != [b["alias"]]:
        raise Abort("isolation des clés")
    for agent in ("claude", "opencode"):
        data = {
            "alias": a["alias"],
            "model": MODELS[0],
            "agent": agent,
            "shell": "powershell",
        }
        verify(
            trial,
            "Configuration " + agent,
            alpha.post("/api/wizard/configure", json=data),
            (200,),
        )
        verify(
            trial,
            "Vérification " + agent,
            alpha.post("/api/wizard/check", json=data),
            (200,),
        )
        verify(
            trial,
            "Assistant étranger",
            beta.post("/api/wizard/check", json=data),
            (403,),
        )
    trial.phase = "rotation concurrente"
    path = f"/api/keys/{a['alias']}/rotate"
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: alpha.post(path, json=operation()), range(4)))
    codes = sorted(r.status_code for r in results)
    trial.record("Rotations simultanées", codes)
    if codes != [200, 409, 409, 409]:
        raise Abort("concurrence")
    rotated = next(r.json() for r in results if r.status_code == 200)
    models(trial, agents, a, "Ancienne clé A", None)
    models(trial, agents, rotated, "Nouvelle clé A", MODELS)
    trial.restart()
    models(trial, agents, rotated, "Clé après redémarrage", MODELS)
    verify(trial, "Session après redémarrage", alpha.get("/api/session"), (200,))
    verify(
        trial,
        "Révocation B",
        admin.post(f"/api/keys/{b['alias']}/revoke", json=operation()),
        (200,),
    )
    models(trial, agents, b, "Clé B révoquée", None)
    trial.phase = "réponse incertaine"
    trial.channels.lose_reply = True
    verify(trial, "Réponse perdue", beta.post("/api/keys", json=operation()), (503,))
    verify(trial, "Émission bloquée", beta.post("/api/keys", json=operation()), (409,))
    uncertain = beta.get("/api/keys").json()[0]
    if uncertain["state"] != "uncertain":
        raise Abort("état incertain")
    verify(
        trial,
        "Réconciliation",
        beta.post(f"/api/keys/{uncertain['alias']}/reconcile", json=operation()),
        (200,),
    )
    trial.phase = "expiration"
    with patch("portal.keys.MAX_LIFETIME", 12):
        short = issue(trial, beta, "Clé à durée courte")
    models(trial, agents, short, "Clé avant expiration", MODELS[:1])
    while time.time() <= short["expires"] + 1:
        trial.guard.check()
        time.sleep(0.25)
    models(trial, agents, short, "Clé expirée", None)
    if beta.get("/api/keys").json()[0]["state"] != "expired":
        raise Abort("expiration locale")
    trial.gateway.revoke(trial.users["beta"], short["alias"])
    trial.record("Nettoyage clé expirée", 200)
    verify(
        trial,
        "Révocation A",
        alpha.post(f"/api/keys/{rotated['alias']}/revoke", json=operation()),
        (200,),
    )
    models(trial, agents, rotated, "Clé A révoquée", None)
    for client, name in ((admin, "admin"), (alpha, "alpha"), (beta, "beta")):
        data = verify(
            trial, "Tableau " + name, client.get("/api/dashboard"), (200,)
        ).json()
        trial.record(
            "Agrégats " + name,
            "indisponibles" if data["usage"] is None else len(data["usage"]),
        )
    verify(trial, "Journal", admin.get("/api/admin/audit"), (200,))
    trial.phase = "terminé"
