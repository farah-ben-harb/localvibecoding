"""Génération de fichiers inertes pour revue et installation par l'administrateur."""

import json
import sys
from pathlib import Path

import yaml

from portal.edge import render
from scripts.portal_runtime import PROFILE, check_profile, vllm_route
from scripts.ubuntu import DATA, PG, ROOT, SITE

UNITS = {
    "pg": ((), (), ()),
    "redis": ((), ("redis.crt", "redis.key", "redis-ca.crt", "redis-password"), ()),
    "engine": ((), ("engine-token",), ()),
    "worker": (
        ("pg", "redis", "engine"),
        (
            "master",
            "salt",
            "database",
            "channel",
            "redis-ca.crt",
            "redis-password",
            "marker",
            "engine-token",
        ),
        (),
    ),
    "admin": (
        ("worker",),
        ("service", "channel", "master", "loopback.crt", "loopback.key"),
        (),
    ),
    "portal": (("admin",), ("service", "loopback.crt", "loopback.key"), ()),
    "agents": (("worker",), ("channel",), ()),
    "nginx": (
        ("portal", "agents"),
        ("portal.crt", "portal.key", "agents.crt", "agents.key", "loopback.crt"),
        ("CAP_NET_BIND_SERVICE",),
    ),
    "monitor": (
        ("nginx",),
        ("channel", "redis-ca.crt", "redis-password", "marker", "public-ca.crt"),
        (),
    ),
}


def unit(name, cfg):
    dependencies, credentials, capabilities = UNITS[name]
    if name == "portal" and cfg["oidc"]:
        credentials += ("oidc-secret",)
    requires = " ".join("lv-" + service + ".service" for service in dependencies)
    if name == "pg":
        executable = f"{PG}/postgres -D {DATA}/pg/data"
    else:
        executable = f"{sys.executable} -m scripts.ubuntu_service {name}"
    if name == "nginx":
        executable = f"/usr/sbin/nginx -c {SITE}/nginx.conf -g 'daemon off;'"
    lines = [
        "[Unit]",
        f"Description=LocalVibeCoding {name}",
        f"Requires={requires}",
        f"After=network.target {requires}",
        "PartOf=localvibe.target",
        "",
        "[Service]",
        f"User=lv{name}",
        f"Group=lv{name}",
        "Type=exec",
        f"WorkingDirectory={ROOT}",
        f"ExecStart={executable}",
        "Restart=on-failure",
        "RestartSec=10s",
        "TimeoutStopSec=45s",
        "UMask=0077",
        "NoNewPrivileges=yes",
        "ProtectSystem=strict",
        "ProtectHome=yes",
        "PrivateTmp=yes",
        "ProtectKernelModules=yes",
        "ProtectKernelTunables=yes",
        "ProtectControlGroups=yes",
        "RestrictSUIDSGID=yes",
        "LimitCORE=0",
        f"StateDirectory=localvibe/{name}",
        "StateDirectoryMode=0700",
        f"RuntimeDirectory=lv-{name}",
        "RuntimeDirectoryMode=0700",
        "StandardError=null",
        "Environment=PYTHONNOUSERSITE=1",
        "Environment=PYTHONDONTWRITEBYTECODE=1",
        f"Environment=HOME={DATA}/{name}",
        "CapabilityBoundingSet=" + " ".join(capabilities),
        "AmbientCapabilities=" + " ".join(capabilities),
    ]
    if name not in ("nginx", "engine"):
        lines.append("PrivateDevices=yes")
    if name not in ("nginx", "portal", "monitor"):
        lines.extend(["IPAddressDeny=any", "IPAddressAllow=localhost"])
    lines.append(
        "StandardOutput=journal" if name == "agents" else "StandardOutput=null"
    )
    if name == "pg":
        lines.append("KillSignal=SIGINT")
    if name == "nginx":
        lines.append("KillSignal=SIGQUIT")
    lines.extend(
        f"LoadCredential={item}:{SITE}/credentials/{item}" for item in credentials
    )
    return "\n".join(lines) + "\n"


def files(cfg):
    config = check_profile(PROFILE)
    config["model_list"] = [vllm_route(cfg["alias"])]
    nginx = render(
        DATA / "nginx",
        cfg["portal"],
        cfg["agents"],
        bind=cfg["bind"],
        management=cfg["management"],
    )
    for item in UNITS["nginx"][1]:
        nginx = nginx.replace(
            f"{DATA}/nginx/{item}", f"/run/credentials/lv-nginx.service/{item}"
        )
    units = {f"lv-{name}.service": unit(name, cfg) for name in UNITS}
    targets = " ".join(units)
    return {
        "profile.json": json.dumps(cfg, indent=2) + "\n",
        "nginx.conf": nginx,
        "litellm.yaml": yaml.safe_dump(config),
        "localvibe.target": f"[Unit]\nDescription=LocalVibeCoding\nRequires={targets}\nAfter={targets}\n[Install]\nWantedBy=multi-user.target\n",
        **units,
    }


def prepare(cfg, output):
    if not output.is_absolute() or output.is_symlink() or output == Path("/"):
        raise ValueError("Sortie isolée requise")
    output.mkdir(mode=0o700, exist_ok=True)
    for name, content in files(cfg).items():
        target = output / name
        if target.is_symlink():
            raise ValueError("Lien interdit")
        if target.exists():
            if target.read_text(encoding="utf-8") != content:
                raise ValueError("Nouvelle version requise")
        else:
            with target.open("x", encoding="utf-8") as file:
                file.write(content)
