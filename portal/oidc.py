"""OIDC facultatif, configuration d'autorité fixe et association hors bande des comptes."""

import base64
import hashlib
import hmac
import re
import secrets
import ssl
import time
from dataclasses import dataclass, field
from urllib.parse import urlencode, urlsplit

import httpx
import jwt
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse

from .auth import DURATION, establish
from .store import audit, digest

router = APIRouter(prefix="/api/oidc")
FLOW = "__Host-portal-flow"
LIFETIME = 300
SCHEMA = """
CREATE TABLE IF NOT EXISTS oidc_links (
    subject_digest TEXT PRIMARY KEY, owner TEXT UNIQUE NOT NULL REFERENCES users(id)
);
CREATE TABLE IF NOT EXISTS oidc_flows (
    state_digest TEXT PRIMARY KEY, browser_digest TEXT NOT NULL, nonce TEXT NOT NULL,
    expires INTEGER NOT NULL
);
"""


@dataclass(frozen=True)
class Provider:
    issuer: str
    client_id: str
    client_secret: str = field(repr=False)
    transport: httpx.MockTransport | None = field(default=None, repr=False)
    ca: object = field(default=True, repr=False)

    authorize_path: str = "authorize"
    token_path: str = "token"
    jwks_path: str = "jwks"

    def __post_init__(self):
        url = urlsplit(self.issuer)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username
            or url.password
            or url.query
            or url.fragment
            or self.issuer.endswith("/")
            or not re.fullmatch(r"[a-zA-Z0-9._:/-]+", self.issuer)
            or any(
                not re.fullmatch(r"[a-zA-Z0-9_-]+(?:/[a-zA-Z0-9_-]+)*", path)
                for path in (self.authorize_path, self.token_path, self.jwks_path)
            )
            or not self.client_id
            or not self.client_secret
            or (self.ca is not True and not isinstance(self.ca, ssl.SSLContext))
            or (
                self.transport is not None
                and not isinstance(self.transport, httpx.MockTransport)
            )
        ):
            raise ValueError("Configuration OIDC invalide")

    def exchange(self, code, verifier, callback, nonce):
        with httpx.Client(
            base_url=self.issuer + "/",
            transport=self.transport,
            verify=self.ca,
            trust_env=False,
            timeout=5,
            follow_redirects=False,
        ) as client:
            response = client.post(
                self.token_path,
                data={
                    "grant_type": "authorization_code",
                    "code": code,
                    "redirect_uri": callback,
                    "code_verifier": verifier,
                },
                auth=(self.client_id, self.client_secret),
            )
            token = response.raise_for_status().json()["id_token"]
            if not isinstance(token, str) or len(token) > 16384:
                raise ValueError
            header = jwt.get_unverified_header(token)
            if (
                header.get("alg") != "RS256"
                or not header.get("kid")
                or set(header) - {"kid", "typ", "alg"}
            ):
                raise ValueError
            keys = client.get(self.jwks_path).raise_for_status().json()["keys"]
            candidates = [key for key in keys if key.get("kid") == header["kid"]]
            if len(candidates) != 1:
                raise ValueError
            key = candidates[0]
            if (
                key.get("kty") != "RSA"
                or key.get("use", "sig") != "sig"
                or key.get("alg", "RS256") != "RS256"
            ):
                raise ValueError
            public = jwt.PyJWK.from_dict(key, algorithm="RS256").key
            if public.key_size < 2048:
                raise ValueError
            claims = jwt.decode(
                token,
                public,
                algorithms=["RS256"],
                issuer=self.issuer,
                audience=self.client_id,
                options={
                    "require": ["iss", "aud", "sub", "exp", "iat", "nonce"],
                    "strict_aud": True,
                },
            )
            if (
                not hmac.compare_digest(claims["nonce"].encode(), nonce.encode())
                or claims.get("azp", self.client_id) != self.client_id
                or not claims["sub"]
                or len(claims["sub"]) > 255
                or type(claims["exp"]) is not int
                or type(claims["iat"]) is not int
            ):
                raise ValueError
            return claims["sub"], claims["exp"]


def subject_digest(issuer, sub):
    return digest(issuer + "\0" + sub)


def bind(db, provider, sub, owner):
    if not sub or len(sub) > 255:
        raise ValueError("Sujet invalide")
    db.execute(
        "INSERT INTO oidc_links VALUES (?,?)",
        (subject_digest(provider.issuer, sub), owner),
    )
    db.execute("DELETE FROM sessions WHERE owner=?", (owner,))
    audit(db, None, "Association OIDC", owner)


def pkce_verifier(browser, flow):
    return hmac.new(browser.encode(), flow.encode(), hashlib.sha256).hexdigest()


def challenge(verifier):
    return (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )


@router.get("/start")
def start(request: Request):
    state = request.app.state
    if not state.store.allow("oidc", 30, 60):
        raise HTTPException(429, "Trop de tentatives.")
    provider = state.oidc
    flow, browser, nonce = (secrets.token_urlsafe(32) for _ in range(3))
    verifier = pkce_verifier(browser, flow)
    now = int(time.time())
    with state.store.transaction() as db:
        db.execute("DELETE FROM oidc_flows WHERE expires<=?", (now,))
        db.execute(
            "INSERT INTO oidc_flows VALUES (?,?,?,?)",
            (digest(flow), digest(browser), nonce, now + LIFETIME),
        )
    params = {
        "client_id": provider.client_id,
        "redirect_uri": state.callback,
        "response_type": "code",
        "scope": "openid",
        "state": flow,
        "nonce": nonce,
        "code_challenge": challenge(verifier),
        "code_challenge_method": "S256",
    }
    response = RedirectResponse(
        provider.issuer + "/" + provider.authorize_path + "?" + urlencode(params),
        status_code=303,
    )
    response.set_cookie(
        FLOW, browser, secure=True, httponly=True, samesite="lax", max_age=LIFETIME
    )
    return response


@router.get("/callback")
def callback(request: Request):
    state = request.app.state
    params = request.query_params
    if (
        set(params) != {"state", "code"}
        or len(params.multi_items()) != 2
        or not params["code"]
        or len(params["code"]) > 1024
        or len(params["state"]) != 43
    ):
        raise HTTPException(403, "Retour OIDC refusé.")
    with state.store.transaction() as db:
        row = db.execute(
            "DELETE FROM oidc_flows WHERE state_digest=? AND browser_digest=? AND expires>? RETURNING *",
            (
                digest(params["state"]),
                digest(request.cookies.get(FLOW, "")),
                int(time.time()),
            ),
        ).fetchone()
    if not row:
        raise HTTPException(403, "Retour OIDC refusé.")
    try:
        sub, expires = state.oidc.exchange(
            params["code"],
            pkce_verifier(request.cookies[FLOW], params["state"]),
            state.callback,
            row["nonce"],
        )
    except (
        httpx.HTTPError,
        jwt.PyJWTError,
        KeyError,
        TypeError,
        ValueError,
        AttributeError,
        OverflowError,
    ):
        raise HTTPException(401, "Identité OIDC non vérifiée.") from None
    response = RedirectResponse("/", status_code=303)
    with state.store.transaction() as db:
        user = db.execute(
            "SELECT id FROM users JOIN oidc_links ON owner=id WHERE subject_digest=? AND enabled=1",
            (subject_digest(state.oidc.issuer, sub),),
        ).fetchone()
        if not user:
            raise HTTPException(403, "Compte non autorisé.")
        establish(
            db, request, response, user["id"], min(DURATION, expires - int(time.time()))
        )
    response.delete_cookie(FLOW, secure=True, httponly=True, samesite="lax")
    return response
