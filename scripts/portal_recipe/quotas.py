"""Qualification explicite des limites avec deux profils et des requêtes synthétiques."""

import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta

from portal.litellm import identity
from portal.store import MODELS

from .checks import issue, login, models, operation, transport, verify
from .cluster import Abort
from .e2e import wizard
from .fixture import BACKENDS, CHAT, MESSAGES, USAGE, prompt


def setup(trial):
    trial.phase = "profils"
    admin = login(trial, "admin")
    clients = {"admin": admin}
    keys = {}
    for name, allowed, rpm, tpm in (
        ("alpha", MODELS, 3, 2048),
        ("beta", MODELS[:1], 30, 64),
    ):
        path = f"/api/admin/users/{trial.users[name]}"
        policy = {
            "enabled": True,
            "models": list(allowed),
            "quota": {"rpm": rpm, "tpm": tpm},
        }
        verify(trial, "Profil " + name, admin.put(path, json=policy), (200,))
        verify(
            trial,
            "Synchronisation " + name,
            admin.post(path + "/sync", json={}),
            (200,),
        )
        client = clients[name] = login(trial, name)
        user = client.get("/api/session").json()["user"]
        trial.gateway.confirm_identity(user)
        if (user["rpm"], user["tpm"], user["models"]) != (rpm, tpm, list(allowed)):
            raise Abort("Profil incohérent")
        trial.record("Limites relues " + name, [rpm, tpm])
        keys[name] = issue(trial, client, "Clé " + name)
    return clients, keys


def call(trial, agents, key, label, route, model, expected):
    trial.guard.check()
    auth = {"authorization": "Bearer " + key["secret"]}
    before = len(trial.channels.fixture.calls)
    response = agents.post(route, json=prompt(model), headers=auth)
    status = response.status_code
    received = len(trial.channels.fixture.calls) - before
    trial.record(label, [status, received])
    if trial.coordination:
        worker = int(response.headers["x-trial-worker"])
        if worker not in trial.channels.worker_ports:
            raise Abort("worker non reconnu")
        trial.record("Worker " + label, worker)
        if status == 503 and trial.channels.events[-1][2] == 503:
            trial.record("Origine du refus", trial.channels.events[-1][-1])
    if received != int(status == 200):
        raise Abort("Transmission inattendue " + label)
    verify(trial, "Contrôle " + label, response, expected)
    if status == 200:
        if trial.channels.fixture.calls[-1] != BACKENDS[model]:
            raise Abort("Routage " + label)
        usage = response.json()["usage"]
        fields = (
            ("input_tokens", "output_tokens")
            if route == MESSAGES
            else ("prompt_tokens", "completion_tokens")
        )
        tokens = [usage[field] for field in fields]
        trial.record("Jetons " + label, tokens)
        if tokens != [USAGE["prompt_tokens"], USAGE["completion_tokens"]]:
            raise Abort("Usage " + label)
        trial.accepted[key["alias"], model] += 1
    return status


def rotate(trial, agents, client, key, label):
    new = issue(trial, client, "Rotation " + label, f"/api/keys/{key['alias']}/rotate")
    models(trial, agents, key, "Ancienne clé " + label)
    return new


def concurrent(trial, agents, key):
    trial.phase = "concurrence"
    before = len(trial.channels.dispatches)
    fixture = trial.channels.fixture
    fixture.hold.set()
    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(
            call, trial, agents, key, "Requête retenue", CHAT, MODELS[0], (200,)
        )
        try:
            if not fixture.entered.wait(5):
                first.result()
                raise Abort("Fournisseur non atteint")
            call(trial, agents, key, "Requête simultanée", MESSAGES, MODELS[0], (429,))
            if first.done():
                raise Abort("Absence de chevauchement")
        finally:
            fixture.hold.clear()
        first.result()
    if trial.coordination:
        if set(trial.channels.dispatches[before:]) != set(trial.channels.worker_ports):
            raise Abort("concurrence sur un seul worker")
        if not any(
            event[3] == "max_parallel_requests"
            for event in trial.channels.events
            if len(event) == 5
        ):
            raise Abort("motif de concurrence absent")


def within(trial, start, label):
    elapsed = time.monotonic() - start
    trial.record("Durée " + label, round(elapsed, 2))
    if elapsed >= 60 or int(time.time() // 60) != trial.minute:
        raise Abort("Changement de fenêtre " + label)


def next_window(trial):
    # Le dernier refus peut lui-même ouvrir une fenêtre de débit pour la nouvelle clé.
    start = time.monotonic()
    while time.monotonic() - start < 61:
        trial.guard.check()
        time.sleep(0.25)
    trial.record("Attente après le dernier refus", round(time.monotonic() - start, 2))
    trial.minute = int(time.time() // 60)


def totals_match(rows, expected):
    by_model = defaultdict(Counter)
    for row in rows:
        by_model[row["model"]].update(
            successes=row["requests"] - row["errors"],
            inputs=row["input"],
            outputs=row["output"],
        )
    return all(
        by_model[model]
        == Counter(
            {
                "successes": expected[model],
                "inputs": USAGE["prompt_tokens"] * expected[model],
                "outputs": USAGE["completion_tokens"] * expected[model],
            }
        )
        for model in MODELS
    )


def row_order(row):
    return (
        row["day"],
        row["model"],
        row["requests"],
        row["input"],
        row["output"],
        row["errors"],
    )


def statistics(trial, clients, aliases):
    trial.phase = "statistiques"
    end = datetime.now(UTC).date()
    deadline = time.monotonic() + 40
    while True:
        trial.guard.check()
        expected = []
        complete = True
        for name in ("alpha", "beta"):
            uid = identity(trial.users[name])
            raw = trial.gateway._request(
                "GET",
                "/user/daily/activity",
                {
                    "user_id": uid,
                    "start_date": (end - timedelta(days=6)).isoformat(),
                    "end_date": end.isoformat(),
                    "page": 1,
                    "page_size": 7,
                },
            )
            rows = []
            for day in raw["results"]:
                for model, record in day["breakdown"]["model_groups"].items():
                    if model not in MODELS:
                        raise Abort("Modèle inattendu dans les agrégats")
                    data = record["metrics"]
                    rows.append(
                        {
                            "day": (
                                date.fromisoformat(day["date"]) - date(1970, 1, 1)
                            ).days,
                            "model": model,
                            "requests": data["api_requests"],
                            "input": data["prompt_tokens"],
                            "output": data["completion_tokens"],
                            "errors": data["failed_requests"],
                        }
                    )
            expected.extend(rows)
            actual = verify(
                trial, "Tableau " + name, clients[name].get("/api/dashboard"), (200,)
            ).json()["usage"]
            trial.record("LiteLLM " + name, rows)
            trial.record("Portail " + name, actual)
            counts = Counter()
            for alias in aliases[name]:
                for model in MODELS:
                    counts[model] += trial.accepted[alias, model]
            if actual != rows or not rows or not totals_match(rows, counts):
                complete = False
        overall = verify(
            trial,
            "Tableau administrateur",
            clients["admin"].get("/api/dashboard"),
            (200,),
        ).json()["usage"]
        total = sum(row["requests"] - row["errors"] for row in expected)
        by_model = Counter()
        for row in expected:
            by_model[BACKENDS[row["model"]]] += row["requests"] - row["errors"]
        if (
            complete
            and sorted(overall or [], key=row_order) == sorted(expected, key=row_order)
            and by_model == Counter(trial.channels.fixture.calls)
        ):
            trial.record("Concordance des tableaux", total)
            return
        if time.monotonic() >= deadline:
            trial.record("Portail administrateur", overall)
            raise Abort("Agrégats divergents")
        time.sleep(2)


def exercise(trial):
    trial.accepted = Counter()
    agents = transport(trial)
    clients, keys = setup(trial)
    a, b = keys["alpha"], keys["beta"]
    for agent in ("claude", "opencode"):
        wizard(trial, clients["alpha"], a, agent)
    trial.phase = "modèles"
    call(trial, agents, b, "Modèle interdit B", CHAT, MODELS[1], (401, 403))
    call(trial, agents, b, "Modèle interdit B Claude", MESSAGES, MODELS[1], (401, 403))
    trial.phase = "RPM et TPM"
    while time.time() % 60 > 10:
        trial.guard.check()
        time.sleep(0.25)
    trial.minute = int(time.time() // 60)
    start = time.monotonic()
    call(trial, agents, a, "A Claude 1", MESSAGES, MODELS[0], (200,))
    call(trial, agents, a, "A OpenCode 2", CHAT, MODELS[1], (200,))
    call(trial, agents, a, "A Claude 3", MESSAGES, MODELS[0], (200,))
    call(trial, agents, a, "A RPM 4", CHAT, MODELS[0], (429,))
    call(trial, agents, b, "B OpenCode 1", CHAT, MODELS[0], (200,))
    call(trial, agents, b, "B Claude 2", MESSAGES, MODELS[0], (200,))
    call(trial, agents, b, "B TPM 3", CHAT, MODELS[0], (429,))
    a = rotate(trial, agents, clients["alpha"], a, "RPM")
    rpm = call(
        trial, agents, a, "A RPM après rotation", MESSAGES, MODELS[0], (429, 200)
    )
    b = rotate(trial, agents, clients["beta"], b, "TPM")
    tpm = call(trial, agents, b, "B TPM après rotation", CHAT, MODELS[0], (429, 200))
    within(trial, start, "rotations")
    if trial.coordination:
        trial.coordination.counters()
    if rpm != 429 or tpm != 429:
        trial.record("Blocage après rotation", [rpm, tpm])
    next_window(trial)
    start = time.monotonic()
    trial.phase = "redémarrage"
    if trial.coordination:
        call(trial, agents, a, "A nouvelle fenêtre 1", CHAT, MODELS[0], (200,))
    else:
        concurrent(trial, agents, a)
    call(trial, agents, a, "A nouvelle fenêtre 2", CHAT, MODELS[0], (200,))
    call(trial, agents, a, "A nouvelle fenêtre 3", CHAT, MODELS[0], (200,))
    call(trial, agents, a, "A avant redémarrage", CHAT, MODELS[0], (429,))
    call(trial, agents, b, "B nouvelle fenêtre 1", CHAT, MODELS[0], (200,))
    call(trial, agents, b, "B nouvelle fenêtre 2", CHAT, MODELS[0], (200,))
    call(trial, agents, b, "B avant redémarrage", CHAT, MODELS[0], (429,))
    if trial.coordination:
        trial.phase = "panne Redis"
        trial.coordination.counters()
        trial.coordination.stop(crash=True)
        call(trial, agents, a, "A Redis indisponible", CHAT, MODELS[0], (503,))
        call(trial, agents, b, "B Redis indisponible", CHAT, MODELS[0], (503,))
        trial.coordination.start(recover=True)
        trial.coordination.counters()
        for name, key in (("A", a), ("B", b)):
            for attempt in range(3):
                result = call(
                    trial,
                    agents,
                    key,
                    name + " après reprise Redis",
                    CHAT,
                    MODELS[0],
                    (429, 503),
                )
                if result == 429:
                    break
                time.sleep(0.5)
            else:
                raise Abort("Coordination indisponible après reprise")
        within(trial, start, "reprise Redis")
        trial.phase = "redémarrage"
    trial.stop_proxy()
    trial.start_proxy()
    trial.check_listeners()
    rpm_restart = call(
        trial, agents, a, "A après redémarrage", CHAT, MODELS[0], (200, 429)
    )
    tpm_restart = call(
        trial, agents, b, "B après redémarrage", CHAT, MODELS[0], (200, 429)
    )
    within(trial, start, "redémarrage")
    if trial.coordination:
        trial.phase = "expiration"
        next_window(trial)
        call(trial, agents, a, "A après expiration", MESSAGES, MODELS[0], (200,))
        call(trial, agents, b, "B après expiration", CHAT, MODELS[0], (200,))
        concurrent(trial, agents, a)
    statistics(
        trial,
        clients,
        {
            "alpha": [keys["alpha"]["alias"], a["alias"]],
            "beta": [keys["beta"]["alias"], b["alias"]],
        },
    )
    for name, key in (("alpha", a), ("beta", b)):
        verify(
            trial,
            "Révocation " + name,
            clients[name].post(f"/api/keys/{key['alias']}/revoke", json=operation()),
            (200,),
        )
        models(trial, agents, key, "Invalide " + name)
    trial.phase = "verdict"
    if rpm != 429 or tpm != 429:
        raise Abort("Contournement par rotation")
    if rpm_restart != 429 or tpm_restart != 429:
        raise Abort("Compteurs réinitialisés au redémarrage")
