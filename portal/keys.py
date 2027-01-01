"""Une opération par identité. Les appels au simulateur se font hors transaction."""

import sqlite3
import time
from typing import Annotated, Literal
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field

from .auth import Input, current, student
from .gateway import Unavailable, Uncertain
from .identities import reserve_sync, synchronize
from .litellm import MAX_LIFETIME
from .store import USER_QUERY, audit, user_data

GATEWAY_ERRORS = (
    Unavailable,
    Uncertain,
    OSError,
    ValueError,
    sqlite3.Error,
    httpx.HTTPError,
)
router = APIRouter(prefix="/api/keys")
SCHEMA = """
CREATE TABLE IF NOT EXISTS keys (
    alias TEXT PRIMARY KEY, owner TEXT REFERENCES users(id), models TEXT, created INTEGER,
    expires INTEGER, state TEXT NOT NULL, operation TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_live_key ON keys(owner)
    WHERE state IN ('creating','active','revoking','uncertain','checking');
CREATE TABLE IF NOT EXISTS pending_creations (
    alias TEXT PRIMARY KEY REFERENCES keys(alias)
);
CREATE TABLE IF NOT EXISTS identities (
    owner TEXT PRIMARY KEY REFERENCES users(id), state TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS operations (
    owner TEXT, id TEXT, action TEXT, PRIMARY KEY(owner,id)
);
"""


class Operation(Input):
    id: str = Field(pattern=r"^[a-f0-9]{32}$")


class Issue(Operation):
    days: Literal[1, 7, 30] | None = None


def initialize(store):
    with store.transaction() as db:
        db.executescript(SCHEMA)


def recover_after_restart(store):
    """Uniquement au démarrage du processus local, sans autre worker actif."""
    with store.transaction() as db:
        db.execute(
            "UPDATE keys SET state='uncertain' WHERE state IN ('creating','revoking','checking')"
        )
        db.execute("UPDATE identities SET state='uncertain' WHERE state='syncing'")


def expire(db):
    db.execute(
        "UPDATE keys SET state='expired' WHERE state='active' AND expires<=?",
        (int(time.time()),),
    )


def list_keys(db, owner=None):
    expire(db)
    query = "SELECT alias,owner,models,created,expires,state FROM keys"
    if owner:
        query += " WHERE owner=?"
    return [
        {**row, "models": row["models"].split(",")}
        for row in db.execute(
            query + " ORDER BY created DESC,rowid DESC", (owner,) if owner else ()
        )
    ]


def owned(db, user, alias, admin_allowed=False):
    row = db.execute("SELECT * FROM keys WHERE alias=?", (alias,)).fetchone()
    if not row or (
        row["owner"] != user["id"] and not (admin_allowed and user["role"] == "admin")
    ):
        raise HTTPException(403, "Clé inaccessible.")
    return row


def active(db, user, alias):
    row = owned(db, user, alias)
    if row["state"] != "active" or row["expires"] <= time.time():
        raise HTTPException(409, "Clé inactive.")
    return row


def reserve(db, actor, owner, operation, action):
    if (
        db.execute(
            "INSERT OR IGNORE INTO operations VALUES (?,?,?)",
            (owner, operation, action),
        ).rowcount
        != 1
    ):
        raise HTTPException(409, "Demande déjà traitée. Vérifiez l’état de la clé.")
    audit(db, actor, action, owner)


def transition(db, alias, expected, state):
    if (
        db.execute(
            "UPDATE keys SET state=? WHERE alias=? AND state=?",
            (state, alias, expected),
        ).rowcount
        != 1
    ):
        raise HTTPException(409, "État de clé modifié.")


def lifetime(state, data):
    if state.mode == "litellm":
        if data.days is not None:
            raise HTTPException(422, "La durée de recette est limitée à 15 minutes.")
        return MAX_LIFETIME
    if type(data.days) is not int:
        raise HTTPException(422, "Durée requise.")
    return data.days * 86400


def create_pending(db, user, operation, seconds, mode):
    row = db.execute(
        USER_QUERY + " WHERE u.id=? AND enabled=1 AND u.role='student'", (user["id"],)
    ).fetchone()
    if not row or not row["models"]:
        raise HTTPException(403, "Aucun modèle autorisé.")
    if db.execute(
        "SELECT 1 FROM keys WHERE owner=? AND state NOT IN ('expired','revoked','failed')",
        (user["id"],),
    ).fetchone():
        raise HTTPException(409, "Une clé existe ou une vérification est en cours.")
    user = user_data(row)
    alias = "portal-" + uuid4().hex
    now = int(time.time())
    expires = now + seconds
    reservation = reserve_sync(db, user["id"]) if mode == "litellm" else None
    db.execute(
        "INSERT INTO keys VALUES (?,?,?,?,?,'creating',?)",
        (alias, user["id"], ",".join(user["models"]), now, expires, operation),
    )
    return alias, user, expires, reservation


def failure(store, owner, alias, expected, error):
    known = isinstance(error, Unavailable)
    state = (
        {"creating": "failed", "revoking": "active", "checking": "uncertain"}[expected]
        if known
        else "uncertain"
    )
    with store.transaction() as db:
        transition(db, alias, expected, state)
        if state == "failed":
            db.execute("DELETE FROM pending_creations WHERE alias=?", (alias,))
        audit(db, owner, "Échec confirmé" if known else "Vérification requise", owner)
    if not known:
        raise HTTPException(
            503, "Réponse incertaine. Vérifiez la clé avant toute nouvelle émission."
        ) from None
    raise HTTPException(
        503, "Passerelle indisponible. Actualisez l’état avant de réessayer."
    ) from None


def issue(state, owner, pending):
    alias, user, expires, reservation = pending
    if reservation is not None:
        try:
            synchronize(state, user, reservation)
        except Uncertain:
            # Aucun appel de génération n’a été envoyé. L’identité reste bloquée.
            with state.store.transaction() as db:
                transition(db, alias, "creating", "failed")
            raise HTTPException(
                503, "Identité à vérifier avant toute émission."
            ) from None
        with state.store.transaction() as db:
            db.execute("INSERT INTO pending_creations VALUES (?)", (alias,))
    try:
        if state.mode == "litellm":
            secret, expires = state.gateway.issue(user, alias, expires)
        else:
            secret = state.gateway.issue(owner, alias, user["models"], expires)
        if not isinstance(secret, str) or not secret:
            raise ValueError
    except GATEWAY_ERRORS as error:
        failure(state.store, owner, alias, "creating", error)
    with state.store.transaction() as db:
        transition(db, alias, "creating", "active")
        db.execute("UPDATE keys SET expires=? WHERE alias=?", (expires, alias))
        db.execute("DELETE FROM pending_creations WHERE alias=?", (alias,))
        audit(db, owner, "Clé créée", owner)
    return {"alias": alias, "secret": secret, "expires": expires}


@router.get("")
def keys(request: Request, user: Annotated[dict, Depends(current)]):
    with request.app.state.store.transaction() as db:
        return list_keys(db, user["id"] if user["role"] == "student" else None)


@router.post("")
def create(data: Issue, request: Request, user: Annotated[dict, Depends(student)]):
    state = request.app.state
    with state.store.transaction() as db:
        expire(db)
        reserve(db, user["id"], user["id"], data.id, "Demande de création")
        pending = create_pending(db, user, data.id, lifetime(state, data), state.mode)
    return issue(state, user["id"], pending)


def revoke(state, user, alias, data, rotate=False):
    seconds = lifetime(state, data) if rotate else None
    with state.store.transaction() as db:
        row = owned(db, user, alias, admin_allowed=not rotate)
        if rotate and row["expires"] <= time.time():
            raise HTTPException(409, "Clé expirée.")
        owner = row["owner"]
        reserve(
            db, user["id"], owner, data.id, "Renouvellement" if rotate else "Révocation"
        )
        transition(db, alias, "active", "revoking")
    try:
        state.gateway.revoke(owner, alias)
    except GATEWAY_ERRORS as error:
        failure(state.store, owner, alias, "revoking", error)
    with state.store.transaction() as db:
        transition(db, alias, "revoking", "revoked")
        audit(db, user["id"], "Clé révoquée", owner)
        if not rotate:
            return {"ok": True}
        pending = create_pending(db, user, data.id, seconds, state.mode)
    return issue(state, owner, pending)


@router.post("/{alias}/revoke")
def delete(
    alias: str,
    data: Operation,
    request: Request,
    user: Annotated[dict, Depends(current)],
):
    return revoke(request.app.state, user, alias, data)


@router.post("/{alias}/rotate")
def rotate(
    alias: str, data: Issue, request: Request, user: Annotated[dict, Depends(student)]
):
    return revoke(request.app.state, user, alias, data, rotate=True)


@router.post("/{alias}/reconcile")
def reconcile(
    alias: str,
    data: Operation,
    request: Request,
    user: Annotated[dict, Depends(current)],
):
    state = request.app.state
    with state.store.transaction() as db:
        row = owned(db, user, alias, admin_allowed=True)
        owner = row["owner"]
        pending_creation = db.execute(
            "SELECT 1 FROM pending_creations WHERE alias=?", (alias,)
        ).fetchone()
        reserve(db, user["id"], owner, data.id, "Vérification")
        transition(db, alias, "uncertain", "checking")
    try:
        if state.gateway.lookup(owner, alias):
            state.gateway.revoke(owner, alias)
        elif pending_creation:
            # Une création tardive reste possible. L’absence seule ne suffit pas.
            raise Uncertain
    except GATEWAY_ERRORS as error:
        failure(state.store, owner, alias, "checking", error)
    with state.store.transaction() as db:
        transition(db, alias, "checking", "revoked")
        db.execute("DELETE FROM pending_creations WHERE alias=?", (alias,))
        audit(db, user["id"], "Absence confirmée", owner)
    return {"ok": True}
