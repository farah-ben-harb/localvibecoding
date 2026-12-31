"""Parcours local explicite. Par défaut, seul le diagnostic en lecture est exécuté."""

import ast
import json
import os
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx
import psutil

from portal.litellm import AGENT_ORIGIN
from portal.wizard import Selection, commands, configuration
from scripts.portal_runtime import CHAT, MESSAGES, MODEL, local_profile

from .checks import issue, login, models, operation, transport, verify
from .cluster import BIN, CACHE, MINIMUM, ROOT, Abort, listeners

MIB = 1024**2
# Provision pour le cluster, le worker, les clients et le contexte d'inférence.
HEADROOM = 2048 * MIB
OLLAMA = "http://127.0.0.1:11434"
NAME = "qwen3:1.7b"
CLIENTS = ROOT / "artifacts/clients"


def executables():
    if sys.platform == "linux":
        return {
            "claude": CLIENTS / "claude",
            "opencode": CLIENTS / "opencode",
            "ollama": CLIENTS / "bin/ollama",
            "redis": Path(os.getenv("TRIAL_REDIS_BINARY", "")),
            "postgres": BIN / "initdb",
            "prisma": CACHE / "node_modules/prisma/query-engine-debian-openssl-3.0.x",
        }
    claude = CLIENTS / "claude.exe"
    if not claude.is_file():
        claude = (
            ROOT
            / ".gateway/claude/node_modules/@anthropic-ai/claude-code-win32-x64/claude.exe"
        )
    return {
        "claude": claude,
        "opencode": Path(os.getenv("APPDATA", ""))
        / "npm/node_modules/@opencode/cli/bin/opencode.exe",
        "redis": CLIENTS / "redis-server.exe",
        "postgres": BIN / "initdb.exe",
        "prisma": CACHE / "node_modules/prisma/query-engine-windows.exe",
    }


def inventory():
    with httpx.Client(
        base_url=OLLAMA, trust_env=False, follow_redirects=False, timeout=3
    ) as client:
        tags = client.get("/api/tags").raise_for_status().json()["models"]
        loaded = client.get("/api/ps").raise_for_status().json()["models"]
    matches = [item["size"] for item in tags if item["name"] == NAME]
    size = matches[0] if len(matches) == 1 else None
    if type(size) is not int or size <= 0 or not isinstance(loaded, list):
        raise Abort("modèle local indisponible")
    return size, len(loaded)


def preflight():
    blockers = []
    local_profile()
    memory = psutil.virtual_memory()
    if (
        sys.platform not in ("win32", "linux")
        or Path(sys.prefix).resolve() != ROOT / ".venv312"
    ):
        blockers.append("environnement dédié")
    if listeners(ollama=sys.platform == "linux"):
        blockers.append("ports occupés")
    binaries = {name: path.is_file() for name, path in executables().items()}
    blockers.extend(name for name, present in binaries.items() if not present)
    try:
        if sys.platform == "linux":
            from .linux import check_isolation
            from .provision import MODEL_BYTES

            check_isolation()
            size, loaded = MODEL_BYTES, 0
        else:
            size, loaded = inventory()
    except PermissionError:
        blockers.append("isolement Linux")
        size = loaded = None
    except (httpx.HTTPError, KeyError, TypeError, ValueError, Abort):
        size = loaded = None
        blockers.append("inventaire Ollama")
    if loaded:
        blockers.append("modèle déjà chargé")
    required = MINIMUM + HEADROOM + (size or 0)
    free = min(memory.available, psutil.virtual_memory().available)
    if free < required:
        blockers.append("mémoire")
    return {
        "utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "mode": "diagnostic",
        "total_mib": memory.total // MIB,
        "free_mib": free // MIB,
        "floor_mib": MINIMUM // MIB,
        "required_mib": (required + MIB - 1) // MIB,
        "model": NAME,
        "model_bytes": size,
        "loaded": loaded,
        "binaries": binaries,
        "blockers": blockers,
    }


def wizard(trial, student, key, agent):
    trial.phase = "assistant " + agent
    shell = "linux" if sys.platform == "linux" else "powershell"
    payload = {"agent": agent, "shell": shell, "model": MODEL, "alias": key["alias"]}
    data = Selection.model_validate(payload)
    check = verify(
        trial,
        "Vérification " + agent,
        student.post("/api/wizard/check", json=payload),
        (200,),
    )
    if check.json() != {"mode": "litellm", "route": "GET /key/list", "model": MODEL}:
        raise Abort("vérification assistant")
    result = verify(
        trial,
        "Configuration " + agent,
        student.post("/api/wizard/configure", json=payload),
        (200,),
    )
    # Les instructions restent du texte. Aucun script retourné par HTTP n'est exécuté.
    if result.json() != commands(data, AGENT_ORIGIN):
        raise Abort("configuration inattendue")
    return configuration(data, AGENT_ORIGIN)


def correct_code(text):
    if len(text) > 1024:
        return False
    lines = text.strip().splitlines()
    if (
        len(lines) >= 3
        and lines[0] in ("```", "```python", "```py")
        and lines[-1] == "```"
    ):
        text = "\n".join(lines[1:-1])
    try:
        return ast.dump(ast.parse(text)) == ast.dump(
            ast.parse("def double(x): return x * 2")
        )
    except (SyntaxError, ValueError):
        return False


def correct_sum(text):
    # Le résultat doit être le seul nombre nouveau, sans accepter un autre résultat contradictoire.
    numbers = re.findall(r"(?<![\w.])[+-]?\d+(?!\w)", text)
    return numbers in (["31"], ["12", "19", "31"])


def run_agent(trial, key, agent, profile, case):
    from scripts.agents import environment, execute
    from scripts.qualify_agents import prepare_client, response, verdict

    trial.phase = agent + " " + case
    trial.guard.check()
    variables, variable, filename, config = profile
    work = trial.root / (agent + "-" + case) / "work"
    work.mkdir(parents=True)
    if sys.platform == "linux":
        from benchmarks.agents.linux_runner import isolated_env

        env = isolated_env(work)
        env["CLAUDE_CONFIG_DIR"] = str(work.parent / "profile/claude")
    else:
        env = environment(work)
    task = None
    if agent == "opencode" and case == "text":
        task = {
            "prompt": "Reply with exactly OK. No explanation, punctuation or markup.",
            "tools": [],
        }
    if case == "arithmetic":
        task = {
            "prompt": "What is 12 plus 19? Answer with the result as digits.",
            "tools": [],
        }
    if case == "code":
        task = {
            "prompt": "Return only Python code. Define double(x) returning x * 2.",
            "tools": [],
        }
    args, env = prepare_client(
        agent,
        case,
        work,
        env,
        key["secret"],
        task=task,
        executable=executables()[agent],
        endpoint=AGENT_ORIGIN,
        model=MODEL,
    )
    if env.get(variable) != key["secret"] or any(
        env.get(k) != v for k, v in variables.items()
    ):
        raise Abort("profil du client")
    if agent == "claude":
        if case != "tool":
            (work / filename).write_text(config, encoding="utf-8")
            args[args.index("--settings") + 1] = str(work / filename)
    else:
        generated = json.loads((work / filename).read_text(encoding="utf-8"))
        base = json.loads(config)
        # Le libellé de la fiche du modèle est fourni par l'assistant du portail.
        generated["providers"]["lab"]["models"][MODEL]["name"] = MODEL
        generated["agents"]["lab"]["system"] = (
            "Answer the user directly in plain text. No tools or commentary."
        )
        generated["agents"]["lab"]["temperature"] = 0
        if (
            generated["providers"] != base["providers"]
            or generated["policies"] != base["policies"]
        ):
            raise Abort("fournisseur OpenCode")
        (work / filename).write_text(json.dumps(generated), encoding="utf-8")
    before = len(trial.entrance.events)
    rejected = len(trial.entrance.rejections)
    trial.entrance.stop_at_period = agent == "opencode" and case == "text"
    try:
        if sys.platform == "linux":
            from .linux import execute_agent

            result = execute_agent(trial, args, work, env)
        else:
            result = execute(args, work, env, guard=trial.guard)
    finally:
        trial.entrance.stop_at_period = False
    trial.guard.check()
    if any(
        secret.encode() in result.stdout + result.stderr
        for secret in trial.channels.secrets
    ):
        raise Abort("secret en sortie agent")
    events = trial.entrance.events[before:]
    route = MESSAGES if agent == "claude" else CHAT
    trial.record("HTTP " + trial.phase, events)
    if trial.entrance.rejections[rejected:]:
        trial.record("Refus " + trial.phase, trial.entrance.rejections[rejected:])
    if result.stop in ("RAM", "route interdite"):
        raise Abort("arrêt de sécurité")
    if (
        result.stop
        or result.returncode
        or [route, 200] not in events
        or any(status != 200 for _, status in events)
    ):
        raise Abort("échec agent")
    text, attempted = response(result.stdout.decode("utf-8"))
    audit = work.parent / "calls.jsonl"
    calls = (
        [json.loads(row) for row in audit.read_text(encoding="utf-8").splitlines()]
        if audit.exists()
        else []
    )
    if case == "arithmetic":
        passed = not calls and not attempted and correct_sum(text)
    elif case == "code":
        passed = not calls and not attempted and correct_code(text)
    else:
        passed = attempted == int(case == "tool") and verdict(
            case, calls, text, None, None
        )
    if not passed:
        if agent == "opencode":
            kinds = {
                "text",
                "error",
                "reasoning",
                "step_start",
                "step_finish",
                "tool_use",
            }
            events = [
                json.loads(line)
                for line in result.stdout.splitlines()
                if line.startswith(b"{")
            ]
            trial.record(
                "Événements OpenCode",
                [
                    event.get("type") if event.get("type") in kinds else "autre"
                    for event in events
                ],
            )
        trial.record(
            "Verdict " + trial.phase,
            {
                "tools": len(calls),
                "attempted": attempted,
                "length": len(text),
                "fenced": text.startswith("```"),
                "function": "def double(" in text,
                "starts_ok": text.startswith("OK"),
                "contains_tag": "<|" in text,
                "contains_escape": "\x1b" in text,
                "ends_ok": text.endswith("OK"),
                "thinking": "<think>" in text,
                "lines": len(text.splitlines()),
                "separator": text[2:3]
                if text[2:3] in (" ", ".", "<", "!", ",", "\n", ":")
                else "autre",
            },
        )
        raise Abort("résultat agent")
    trial.record(
        trial.phase, {"requests": events.count([route, 200]), "tools": len(calls)}
    )


def dashboard(trial, student):
    trial.phase = "consommation cumulée"
    expected = sum(
        path in (CHAT, MESSAGES) and code == 200 for path, code in trial.entrance.events
    )
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        trial.guard.check()
        data = verify(
            trial, "Tableau étudiant", student.get("/api/dashboard"), (200,)
        ).json()
        rows = trial.gateway.activity(trial.users["alpha"], data["start"])
        if (
            rows
            and data["usage"] == rows
            and all(row["model"] == MODEL for row in rows)
        ):
            total = sum(row["requests"] - row["errors"] for row in rows)
            if (
                total == expected
                and sum(row["input"] for row in rows)
                and sum(row["output"] for row in rows)
            ):
                trial.record("Agrégats concordants", rows)
                return
        time.sleep(2)
    raise Abort("statistiques incomplètes ou divergentes")


def student_profile(trial, admin, name, rpm):
    student = login(trial, name)
    path = f"/api/admin/users/{trial.users[name]}"
    policy = {"enabled": True, "models": [MODEL], "quota": {"rpm": rpm, "tpm": 32768}}
    verify(trial, "Profil " + name, admin.put(path, json=policy), (200,))
    verify(
        trial, "Synchronisation " + name, admin.post(path + "/sync", json={}), (200,)
    )
    user = student.get("/api/session").json()["user"]
    trial.gateway.confirm_identity(user)
    if (user["rpm"], user["tpm"], user["models"]) != (rpm, 32768, [MODEL]):
        raise Abort("limites par identité")
    trial.record("Limites relues " + name, [rpm, 32768])
    return student, issue(trial, student, "Création " + name)


def revoke(trial, student, agents, key, label):
    verify(
        trial,
        "Révocation " + label,
        student.post(f"/api/keys/{key['alias']}/revoke", json=operation()),
        (200,),
    )
    models(trial, agents, key, "Accès après révocation " + label, None)


def rate_probe(trial, agents, admin):
    trial.phase = "quota réel"
    student, key = student_profile(trial, admin, "beta", 1)
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": "Reply only OK. /no_think"}],
        "max_tokens": 12,
        "stream": False,
    }
    agents.timeout = httpx.Timeout(90, connect=3)

    def request(label, key, expected):
        auth = {"authorization": "Bearer " + key["secret"]}
        return verify(
            trial, label, agents.post(CHAT, json=body, headers=auth), (expected,)
        )

    while time.time() % 60 > 8:
        trial.guard.check()
        time.sleep(0.25)
    window = int(time.time() // 60)
    start = time.monotonic()
    response = request("Qwen direct B", key, 200).json()
    usage = response["usage"]
    if not response["choices"][0]["message"]["content"].strip():
        raise Abort("réponse Qwen vide")
    tokens = [usage["prompt_tokens"], usage["completion_tokens"]]
    if any(type(n) is not int or n <= 0 for n in tokens):
        raise Abort("usage Qwen absent")
    trial.record("Jetons Qwen B", tokens)
    if int(time.time() // 60) != window:
        raise Abort("fenêtre expirée au chargement du modèle")
    request("Limite RPM B", key, 429)
    rotated = issue(trial, student, "Rotation B", f"/api/keys/{key['alias']}/rotate")
    models(trial, agents, key, "Ancienne clé B", None)
    request("Limite RPM B après rotation", rotated, 429)
    trial.record("Durée de la fenêtre testée", round(time.monotonic() - start, 2))
    if int(time.time() // 60) != window:
        raise Abort("fenêtre expirée après rotation")
    revoke(trial, student, agents, rotated, "beta")


def exercise(trial):
    agents = transport(trial)
    admin = login(trial, "admin")
    student, key = student_profile(trial, admin, "alpha", 8)
    models(trial, agents, key, "Accès initial", [MODEL])
    failures = []
    for agent, cases in (
        ("claude", ("text", "code", "tool")),
        ("opencode", ("text", "arithmetic")),
    ):
        profile = wizard(trial, student, key, agent)
        for case in cases:
            try:
                run_agent(trial, key, agent, profile, case)
            except Abort as exc:
                if str(exc) not in ("échec agent", "résultat agent"):
                    raise
                trial.record("Échec " + trial.phase, str(exc))
                if (
                    agent == "opencode"
                    and case == "text"
                    and str(exc) == "résultat agent"
                ):
                    trial.record("Conformité de la réponse exacte OpenCode", "échec")
                else:
                    failures.append(trial.phase)
    if any(
        code == 200 and path in (CHAT, MESSAGES) for path, code in trial.entrance.events
    ):
        dashboard(trial, student)
    else:
        failures.append("aucune réponse")
    rotated = issue(trial, student, "Rotation", f"/api/keys/{key['alias']}/rotate")
    models(trial, agents, key, "Ancienne clé", None)
    models(trial, agents, rotated, "Nouvelle clé", [MODEL])
    revoke(trial, student, agents, rotated, "alpha")
    rate_probe(trial, agents, admin)
    trial.phase = "verdict"
    if failures:
        raise Abort("scénarios incomplets")


if __name__ == "__main__":
    if sys.argv[1:]:
        sys.exit(2)
    report = preflight()
    print(json.dumps(report, ensure_ascii=True))
    sys.exit(int(bool(report["blockers"])))
