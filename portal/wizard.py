"""Instructions locales. Le simulateur ne lance aucun client et ne transmet aucun prompt."""
import json
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Request

from .auth import Input, student
from .gateway import Unavailable, Uncertain
from .keys import active
from .store import audit

router = APIRouter(prefix="/api/wizard")
BASE = "http://127.0.0.1:4000"
TEMPLATES = Path(__file__).resolve().parents[1] / "config/agents"


class Selection(Input):
    agent: Literal["claude", "opencode"]
    model: str
    alias: str
    shell: Literal["powershell", "linux", "macos"]


def configuration(data):
    model = data.model
    if data.agent == "claude":
        variables = {
            "ANTHROPIC_BASE_URL": BASE, "ANTHROPIC_MODEL": model,
            "CLAUDE_CODE_SUBAGENT_MODEL": model, "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
            "DISABLE_TELEMETRY": "1", "DISABLE_AUTOUPDATER": "1", "DISABLE_ERROR_REPORTING": "1",
            "CLAUDE_CODE_MAX_OUTPUT_TOKENS": "256", "MAX_THINKING_TOKENS": "0",
        }
        for variant in ("HAIKU", "SONNET", "OPUS", "FABLE"):
            variables[f"ANTHROPIC_DEFAULT_{variant}_MODEL"] = model
        return variables, "ANTHROPIC_AUTH_TOKEN", "claude-settings.json", (TEMPLATES / "claude.json").read_text(
            encoding="utf-8")
    config = json.loads((TEMPLATES / "opencode.json").read_text(encoding="utf-8"))
    provider = config["providers"]["lab"]
    template = provider["models"]["local-qwen-1.7b"]
    provider["models"] = {model: {**template, "name": model}}
    config["model"] = config["agents"]["lab"]["model"] = "lab/" + model
    variables = {f"OPENCODE_DISABLE_{flag}": "true" for flag in (
        "AUTOUPDATE", "MODELS_FETCH", "DEFAULT_PLUGINS", "TELEMETRY")}
    return variables, "LAB_OPENCODE_KEY", "opencode.json", json.dumps(config, indent=2, ensure_ascii=False)


def commands(data):
    variables, secret, filename, config = configuration(data)
    variables.update({"HTTPS_PROXY": "http://127.0.0.1:1", "HTTP_PROXY": "http://127.0.0.1:1",
                      "NO_PROXY": "127.0.0.1,localhost"})
    if data.shell == "powershell":
        lines = [f"$env:{name} = '{value}'" for name, value in variables.items()]
        lines += [f"$env:{secret} = Read-Host 'Clé virtuelle' -MaskInput",
                  f"@'\n{config.rstrip()}\n'@ | Out-File -LiteralPath ./{filename} -Encoding utf8 -NoClobber"]
        cleanup = f"Remove-Item Env:{secret}"
    else:
        lines = [f"export {name}='{value}'" for name, value in variables.items()]
        lines += ["printf 'Clé virtuelle : '", "stty -echo", f"IFS= read -r {secret}", "stty echo",
                  f"printf '\\n'\nexport {secret}",
                  f"(set -C\ncat > {filename} <<'PORTAL_CONFIG'\n{config.rstrip()}\nPORTAL_CONFIG\n)"]
        cleanup = f"unset {secret}"
    return {"commands": "\n".join(lines), "cleanup": cleanup, "filename": filename,
            "endpoint": BASE if data.agent == "claude" else BASE + "/v1", "variable": secret}


@router.post("/configure")
def configure(data: Selection, request: Request, user: Annotated[dict, Depends(student)]):
    with request.app.state.store.transaction() as db:
        row = active(db, user, data.alias)
        if data.model not in user["models"] or data.model not in row["models"].split(","):
            raise HTTPException(403, "Modèle interdit.")
        audit(db, user["id"], "Configuration " + data.agent)
    return commands(data)


@router.post("/check")
def check(data: Selection, request: Request, user: Annotated[dict, Depends(student)]):
    state = request.app.state
    with state.store.transaction() as db:
        row = active(db, user, data.alias)
        if data.model not in user["models"] or data.model not in row["models"].split(","):
            raise HTTPException(403, "Modèle interdit.")
    try:
        models = state.gateway.models(user["id"], data.alias)
    except (Unavailable, Uncertain):
        raise HTTPException(503, "Vérification simulée impossible.") from None
    if data.model not in models:
        raise HTTPException(403, "Modèle interdit.")
    return {"mode": "simulation", "route": "GET /v1/models", "model": data.model}
