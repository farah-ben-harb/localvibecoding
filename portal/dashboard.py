"""Agrégats locaux limités à l’identité de la session ou au rôle administrateur."""
import sqlite3
import time
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import Field

from .auth import Credentials, Input, admin, current
from .gateway import counters
from .keys import list_keys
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
            uid = add_user(db, data.login, data.name, "student", data.password, MODELS[:1])
            audit(db, actor["id"], "Compte créé", uid)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Identifiant déjà utilisé.") from None
    return {"id": uid}


@router.put("/admin/users/{uid}")
def update(uid: str, data: Settings, request: Request, actor: Annotated[dict, Depends(admin)]):
    models = data.checked_models()
    with request.app.state.store.transaction() as db:
        row = db.execute("SELECT * FROM users WHERE id=? AND role='student'", (uid,)).fetchone()
        if not row:
            raise HTTPException(403, "Compte inaccessible.")
        if data.enabled != row["enabled"] or models != row["models"]:
            if any(k["state"] not in ("revoked", "failed", "expired") for k in list_keys(db, uid)):
                raise HTTPException(409, "Révoquez la clé avant de modifier les accès.")
            db.execute("DELETE FROM sessions WHERE owner=?", (uid,))
        db.execute("UPDATE users SET models=?,enabled=?,rpm=?,tpm=? WHERE id=?",
                   (models, data.enabled, data.quota.rpm if data.quota else None,
                    data.quota.tpm if data.quota else None, uid))
        audit(db, actor["id"], "Droits et quotas modifiés", uid)
    return {"ok": True}


@router.put("/admin/profile")
def profile(data: Quota, request: Request, actor: Annotated[dict, Depends(admin)]):
    with request.app.state.store.transaction() as db:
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
    condition = "at>=?" if global_view else "at>=? AND owner=?"
    params = (start,) if global_view else (start, owner)
    with state.store.transaction() as db:
        keys = list_keys(db, owner)
        rows = db.execute(f"""
            SELECT model, at/86400 AS day, count(*) AS requests,
            sum(input) AS input, sum(output) AS output, sum(status>=400) AS errors,
            sum(status=429) AS exceeded
            FROM usage WHERE {condition} GROUP BY model, day ORDER BY day
        """, params)
        result = {"usage": [dict(row) for row in rows], "start": start, "keys": keys,
                  "online": bool(state.gateway.available())}
        if global_view:
            result["users"] = [user_data(row) for row in db.execute(USER_QUERY + " ORDER BY name")]
            result["profile"] = dict(db.execute("SELECT rpm,tpm FROM profiles WHERE role='student'").fetchone())
            result["denied"] = db.execute(
                "SELECT count(*) FROM audit WHERE action='Connexion refusée' AND at>=?", (start,)
            ).fetchone()[0]
        else:
            result["window"] = dict(counters(db, owner, now))
    return result
