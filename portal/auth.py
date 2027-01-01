import hmac
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from .store import USER_QUERY, audit, digest, password_hash, user_data

router = APIRouter(prefix="/api")
COOKIE = "portal_session"
DURATION = 3600


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Credentials(Input):
    login: str = Field(pattern=r"^[a-z][a-z0-9._-]{1,39}$")
    password: str = Field(min_length=1, max_length=128, repr=False)


def session(request: Request):
    token = request.cookies.get(COOKIE, "")
    with request.app.state.store.transaction() as db:
        row = db.execute("SELECT * FROM sessions WHERE digest=? AND expires>?",
                         (digest(token), int(time.time()))).fetchone()
        user = None if row is None else db.execute(
            USER_QUERY + " WHERE u.id=? AND enabled=1", (row["owner"],)).fetchone()
    if not user:
        raise HTTPException(401, "Session absente ou expirée.")
    if request.method != "GET":
        header = request.headers.get("x-csrf-token", "").encode()
        if not hmac.compare_digest(header, row["csrf"].encode()):
            raise HTTPException(403, "Jeton de session invalide.")
    if not request.app.state.store.allow("user:" + user["id"], 120):
        raise HTTPException(429, "Trop de requêtes. Réessayez dans une minute.")
    return {"user": user_data(user), "csrf": row["csrf"]}


def current(identity: Annotated[dict, Depends(session)]):
    return identity["user"]


def student(user: Annotated[dict, Depends(current)]):
    if user["role"] != "student":
        raise HTTPException(403, "Accès étudiant requis.")
    return user


def admin(user: Annotated[dict, Depends(current)]):
    if user["role"] != "admin":
        raise HTTPException(403, "Accès administrateur requis.")
    return user


@router.post("/login")
def login(data: Credentials, request: Request, response: Response):
    if request.app.state.oidc is not None:
        raise HTTPException(403, "Authentification OIDC requise.")
    store = request.app.state.store
    if not store.allow("login", 10):
        raise HTTPException(429, "Trop de tentatives. Réessayez dans une minute.")
    with store.transaction() as db:
        row = db.execute("SELECT id,salt,password,enabled FROM users WHERE login=?", (data.login,)).fetchone()
    salt = row["salt"] if row else secrets.token_bytes(16)
    computed = password_hash(data.password, salt)
    if not row or not hmac.compare_digest(computed, row["password"]) or not row["enabled"]:
        with store.transaction() as db:
            audit(db, None, "Connexion refusée")
        raise HTTPException(401, "Identifiants invalides.")
    with store.transaction() as db:
        return establish(db, request, response, row["id"], DURATION)


def establish(db, request, response, owner, duration):
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    now = int(time.time())
    user = db.execute(USER_QUERY + " WHERE u.id=? AND enabled=1", (owner,)).fetchone()
    if not user or duration <= 0:
        raise HTTPException(401, "Session refusée.")
    db.execute("DELETE FROM sessions WHERE expires<=? OR digest=?", (now, digest(request.cookies.get(COOKIE, ""))))
    db.execute("INSERT INTO sessions VALUES (?,?,?,?)", (digest(token), owner, csrf, now + duration))
    audit(db, owner, "Connexion")
    response.set_cookie(COOKIE, token, max_age=duration, httponly=True, samesite="strict",
                        secure=request.app.state.secure)
    return {"user": user_data(user), "csrf": csrf}


@router.get("/session")
def info(identity: Annotated[dict, Depends(session)]):
    return identity


@router.post("/logout")
def logout(request: Request, response: Response, user: Annotated[dict, Depends(current)]):
    with request.app.state.store.transaction() as db:
        db.execute("DELETE FROM sessions WHERE digest=?", (digest(request.cookies[COOKIE]),))
        audit(db, user["id"], "Déconnexion")
    response.delete_cookie(COOKIE, httponly=True, samesite="strict", secure=request.app.state.secure)
    return {"ok": True}
