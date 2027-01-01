"""Agrégats locaux limités à l’identité de la session ou au rôle administrateur."""
import sqlite3
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field

from .auth import Credentials, Input, admin, current
from .gateway import Uncertain, counters
from .identities import check_editable
from .keys import GATEWAY_ERRORS, Operation, list_keys, revoke
from .store import MODELS, USER_QUERY, add_user, audit, user_data

router = APIRouter(prefix="/api")


class Quota(Input):
    rpm: int = Field(ge=1, le=60)
    tpm: int = Field(ge=1, le=32768)


class Settings(Input):
    models: list[str] = Field(max_length=2)
    enabled: bool
    quota: Quota | None

    def checked_models(self):
        if not set(self.models) <= set(MODELS) or len(self.models) != len(set(self.models)):
            raise HTTPException(422, "Modèles invalides.")
        return ",".join(self.models)


class NewStudent(Credentials):
    name: str = Field(min_length=2, max_length=60, pattern=r"^[\wÀ-ÿ .’'-]+$")
    password: str = Field(min_length=16, max_length=128, repr=False)


@router.post("/admin/users")
def create_student(data: NewStudent, request: Request, actor: Annotated[dict, Depends(admin)]):
    try:
        with request.app.state.store.transaction() as db:
            uid = add_user(db, data.login, data.name, "student", data.password, request.app.state.models[:1])
            audit(db, actor["id"], "Compte créé", uid)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Identifiant déjà utilisé.") from None
    return {"id": uid}


@router.put("/admin/users/{uid}")
def update(uid: str, data: Settings, request: Request, actor: Annotated[dict, Depends(admin)]):
    models = data.checked_models()
    if not set(data.models) <= set(request.app.state.models):
        raise HTTPException(422, "Modèle hors profil.")
    with request.app.state.store.transaction() as db:
        row = db.execute("SELECT * FROM users WHERE id=? AND role='student'", (uid,)).fetchone()
        if not row:
            raise HTTPException(403, "Compte inaccessible.")
        if request.app.state.mode == "litellm":
            check_editable(db, uid)
            if data.enabled and not row["enabled"]:
                try:
                    request.app.state.gateway.require_no_live_key(uid)
                except GATEWAY_ERRORS:
                    raise HTTPException(503, "Révocation à vérifier.") from None
            if data.enabled and not models:
                raise HTTPException(422, "Un compte actif doit avoir au moins un modèle.")
        if request.app.state.mode == "litellm" or data.enabled != row["enabled"] or models != row["models"]:
            if any(k["state"] not in ("revoked", "failed", "expired") for k in list_keys(db, uid)):
                raise HTTPException(409, "Révoquez la clé avant de modifier les accès.")
            if data.enabled != row["enabled"] or models != row["models"]:
                db.execute("DELETE FROM sessions WHERE owner=?", (uid,))
        db.execute("UPDATE users SET models=?,enabled=?,rpm=?,tpm=? WHERE id=?",
                   (models, data.enabled, data.quota.rpm if data.quota else None,
                    data.quota.tpm if data.quota else None, uid))
        audit(db, actor["id"], "Droits et quotas modifiés", uid)
    return {"ok": True}


@router.post("/admin/users/{uid}/disable")
def disable(uid: str, data: Operation, request: Request, actor: Annotated[dict, Depends(admin)]):
    """Couper les sessions avant la révocation. Une réponse incertaine exige réconciliation."""
    state = request.app.state
    with state.store.transaction() as db:
        target = db.execute("SELECT id FROM users WHERE id=? AND role='student'", (uid,)).fetchone()
        if not target:
            raise HTTPException(403, "Compte inaccessible.")
        rows = list_keys(db, uid)
        pending = [row for row in rows if row["state"] not in ("revoked", "failed", "expired")]
        if pending and pending[0]["state"] != "active":
            raise HTTPException(409, "Opération en cours. Vérifiez la clé avant la désactivation.")
        db.execute("UPDATE users SET enabled=0 WHERE id=?", (uid,))
        db.execute("DELETE FROM sessions WHERE owner=?", (uid,))
        audit(db, actor["id"], "Compte désactivé", uid)
    if pending:
        revoke(state, actor, pending[0]["alias"], data)
    if state.mode == "litellm":
        try:
            state.gateway.require_no_live_key(uid)
        except GATEWAY_ERRORS:
            raise HTTPException(503, "Révocation à vérifier.") from None
    return {"ok": True}


@router.put("/admin/profile")
def profile(data: Quota, request: Request, actor: Annotated[dict, Depends(admin)]):
    with request.app.state.store.transaction() as db:
        if request.app.state.mode == "litellm" and (
            db.execute("SELECT 1 FROM identities WHERE state!='ready'").fetchone()
            or any(k["state"] not in ("revoked", "failed", "expired") for k in list_keys(db))
        ):
            raise HTTPException(409, "Révoquez les clés et vérifiez les synchronisations en attente.")
        db.execute("UPDATE profiles SET rpm=?,tpm=? WHERE role='student'", (data.rpm, data.tpm))
        audit(db, actor["id"], "Quota du profil étudiant modifié")
    return {"ok": True}


@router.get("/admin/audit")
def journal(request: Request, actor: Annotated[dict, Depends(admin)]):
    with request.app.state.store.transaction() as db:
        return [dict(row) for row in db.execute("""
            SELECT a.at, u.login AS actor, a.action, t.login AS target
            FROM audit a LEFT JOIN users u ON a.actor=u.id LEFT JOIN users t ON a.target=t.id
            ORDER BY a.id DESC LIMIT 100
        """)]


@router.get("/dashboard")
def dashboard(request: Request, user: Annotated[dict, Depends(current)]):
    state = request.app.state
    global_view = user["role"] == "admin"
    owner = None if global_view else user["id"]
    now = int(time.time())
    start = now - now % 86400 - 6 * 86400
    with state.store.transaction() as db:
        keys = list_keys(db, owner)
        result = {"usage": None, "mode": state.mode, "start": start, "keys": keys, "online": None,
                  "source": "simulation" if state.mode == "simulation" else state.gateway.source}
        if state.mode == "litellm":
            owners = [row["owner"] for row in db.execute(
                "SELECT owner FROM identities WHERE ? IS NULL OR owner=?", (owner, owner))]
            if global_view:
                result["scope"] = "Étudiants synchronisés du portail"
        if state.mode == "simulation":
            rows = db.execute("""
                SELECT model, at/86400 AS day, count(*) AS requests,
                sum(input) AS input, sum(output) AS output, sum(status>=400) AS errors,
                sum(status=429) AS exceeded
                FROM usage WHERE at>=? AND (? IS NULL OR owner=?) GROUP BY model, day ORDER BY day
            """, (start, owner, owner))
            result["usage"] = [dict(row) for row in rows]
            result["online"] = bool(state.gateway.available())
        if global_view:
            result["users"] = [user_data(row) for row in db.execute(USER_QUERY + " ORDER BY name")]
            result["profile"] = dict(db.execute("SELECT rpm,tpm FROM profiles WHERE role='student'").fetchone())
            result["denied"] = db.execute(
                "SELECT count(*) FROM audit WHERE action='Connexion refusée' AND at>=?", (start,)
            ).fetchone()[0]
        else:
            result["window"] = dict(counters(db, owner, now)) if state.mode == "simulation" else None
    if state.mode == "litellm" and owners:
        try:
            result["usage"] = [row for uid in owners for row in state.gateway.activity(uid, start)]
        except Uncertain:
            # Une réponse partielle ne doit pas être présentée comme une statistique globale.
            result["usage"] = None
    return result
