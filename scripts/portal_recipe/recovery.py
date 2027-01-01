"""Restauration de données fictives dans une base vierge et un second répertoire AOF."""

import sqlite3

from scripts.portal_runtime import probe
from scripts.ubuntu_ops import authorize, restore, snapshot

from .cluster import Abort


def exercise(trial):
    trial.phase = "sauvegarde"
    cluster = trial.cluster
    cluster.setup(recovery=True)
    with cluster.connect() as db:
        db.execute("CREATE TABLE sample (id integer primary key, tokens integer)")
        db.execute("INSERT INTO sample VALUES (1, 42)")
    with cluster.connect(admin=True) as db:
        db.execute("CREATE DATABASE portal_restore OWNER trial_app")
        db.execute("REVOKE ALL ON DATABASE portal_restore FROM PUBLIC")
    trial.store.initialize("litellm")
    redis = trial.coordination
    redis.start(activate=False)
    marker = redis.root / "initialized"
    authorize(redis.client, redis.marker, marker, expected=None)
    redis.client.set("test:counter", 5)
    redis.expected_entries = redis.client.dbsize()
    redis.stop()
    aof = redis.root / "appendonlydir"
    backup = trial.root / "snapshot"
    trial.guard.check()
    snapshot(
        backup,
        trial.store.path,
        aof,
        cluster.password,
        database_name="portal_trial",
        user="trial_app",
    )
    trial.record("Sauvegarde des trois stockages", 1)
    aof.rename(redis.root / "source-aof")
    trial.phase = "restauration"
    restored = trial.root / "restored.sqlite"
    restore(
        backup,
        restored,
        aof,
        cluster.password,
        database_name="portal_restore",
        user="trial_app",
    )
    with cluster.connect(restored=True) as db:
        if db.execute("SELECT id,tokens FROM sample").fetchall() != [(1, 42)]:
            raise Abort("Données PostgreSQL divergentes")
    trial.record("Ligne PostgreSQL restaurée", 1)
    with sqlite3.connect(restored) as db:
        if db.execute("SELECT mode FROM portal_mode").fetchone() != ("litellm",):
            raise Abort("Mode portail divergent")
    trial.record("État du portail restauré", 1)
    redis.start(recover=True, activate=False)
    try:
        authorize(
            redis.client, redis.marker, marker, expected=redis.expected_entries + 1
        )
    except ValueError:
        trial.record("Reprise avec nombre incorrect refusée", 1)
    else:
        raise Abort("Reprise injustifiée")
    if probe(redis.client, redis.marker):
        raise Abort("Coordination active avant contrôle")
    authorize(redis.client, redis.marker, marker, expected=redis.expected_entries)
    trial.record("Reprise après contrôle du stockage", 1)
    if redis.client.get("test:counter") != b"5" or not probe(
        redis.client, redis.marker
    ):
        raise Abort("Compteur Redis divergent")
    trial.record("Compteur Redis restauré", 5)
    trial.record("Comptes et clés émis", 0)
    trial.guard.check()
