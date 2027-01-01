"""Synchronisation explicite des droits. Les réservations survivent aux redémarrages."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import admin
from .gateway import Uncertain
from .store import USER_QUERY, audit, user_data

router = APIRouter(prefix="/api/admin/users")


def check_editable(db, owner):
    if db.execute(
        "SELECT 1 FROM identities WHERE owner=? AND state!='ready'", (owner,)
    ).fetchone():
        raise HTTPException(409, "Synchronisation à vérifier avant toute modification.")


def reserve_sync(db, owner, *, verify=False):
    row = db.execute("SELECT state FROM identities WHERE owner=?", (owner,)).fetchone()
    if row and row["state"] != "ready" and not (verify and row["state"] == "uncertain"):
        raise HTTPException(409, "Synchronisation de l’identité en attente.")
    db.execute("INSERT OR REPLACE INTO identities VALUES (?,'syncing')", (owner,))
    return row is None, bool(row and row["state"] == "uncertain")


def synchronize(state, user, reservation):
    provision, verify = reservation
    owner = user["id"]
    try:
        if verify:
            state.gateway.confirm_identity(user)
        else:
            state.gateway.sync_identity(user, provision=provision)
    except Uncertain:
        with state.store.transaction() as db:
            db.execute(
                "UPDATE identities SET state='uncertain' WHERE owner=?", (owner,)
            )
            audit(db, None, "Synchronisation à vérifier", owner)
        raise
    with state.store.transaction() as db:
        db.execute("UPDATE identities SET state='ready' WHERE owner=?", (owner,))
        audit(db, None, "Droits confirmés", owner)


@router.post("/{uid}/sync")
def sync(uid: str, request: Request, actor: Annotated[dict, Depends(admin)]):
    state = request.app.state
    if state.mode != "litellm":
        raise HTTPException(409, "Synchronisation réservée au mode LiteLLM.")
    with state.store.transaction() as db:
        row = db.execute(
            USER_QUERY + " WHERE u.id=? AND u.role='student' AND enabled=1", (uid,)
        ).fetchone()
        if not row or not row["models"]:
            raise HTTPException(403, "Compte inaccessible.")
        if db.execute(
            "SELECT 1 FROM keys WHERE owner=? AND state NOT IN ('expired','revoked','failed')",
            (uid,),
        ).fetchone():
            raise HTTPException(409, "Vérifiez les clés avant la synchronisation.")
        reservation = reserve_sync(db, uid, verify=True)
        audit(db, actor["id"], "Synchronisation demandée", uid)
    try:
        synchronize(state, user_data(row), reservation)
    except Uncertain:
        raise HTTPException(
            503, "Droits non confirmés. Vérification requise."
        ) from None
    return {"ok": True}
