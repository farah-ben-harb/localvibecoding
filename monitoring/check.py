"""Vérification locale du provisioning et mesure du coût des processus."""
import argparse
import json
import sys
import time
from pathlib import Path

import httpx
import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.vault import ROOT, STATE, read


def require(condition, label):
    if not condition:
        raise RuntimeError(label)


def prometheus():
    with httpx.Client(base_url="http://127.0.0.1:9090", trust_env=False, timeout=10) as client:
        for _ in range(65):
            targets = client.get("/api/v1/targets").raise_for_status().json()["data"]["activeTargets"]
            groups = client.get("/api/v1/rules").raise_for_status().json()["data"]["groups"]
            rules = [r for g in groups for r in g["rules"]]
            healthy = {t["labels"]["job"] for t in targets if t["health"] == "up"}
            if healthy == {"lab", "prometheus"} and len(rules) == 6 and all(r["health"] == "ok" for r in rules):
                break
            time.sleep(1)
        else:
            raise RuntimeError("Cibles ou règles indisponibles")
        print("Cibles actives", len(targets), "Règles saines", len(rules))
        for rule in rules:
            if rule["state"] != "inactive":
                print(rule["name"], rule["state"])
        for expr in ("lab_service_up", "lab_gpu_available", "lab_gpu_percent", "lab_gpu_temperature_celsius",
                     "lab_ram_bytes", "lab_vram_bytes", "lab_gateway_tokens_total", "lab_gateway_ttft_seconds_sum",
                     "sum by (status) (lab_gateway_requests_total)", "sum by (outcome) (lab_mcp_calls_total)"):
            data = client.get("/api/v1/query", params={"query": expr}).raise_for_status().json()
            for item in data["data"]["result"]:
                labels = item["metric"]
                print(expr, *(labels[key] for key in ("service", "state", "model", "direction", "status", "outcome")
                             if key in labels), item["value"][1])


def grafana():
    with httpx.Client(base_url="http://127.0.0.1:3000", trust_env=False, timeout=10) as client:
        client.get("/api/health").raise_for_status()
        require(client.get("/api/search").status_code == 401, "Contrôle Grafana")
        print("Accès anonyme refusé")
        client.auth = ("admin", read("grafana-admin"))
        health = client.get("/api/datasources/uid/lab-prometheus/health").raise_for_status().json()
        require(health["status"] == "OK", "Source Prometheus")
        print("Source Prometheus OK")
        for file in sorted((ROOT / "monitoring/grafana/dashboards").glob("*.json")):
            expected = json.loads(file.read_text(encoding="utf-8"))
            uid = expected["uid"]
            dashboard = client.get("/api/dashboards/uid/" + uid).raise_for_status().json()["dashboard"]
            queries = []
            for panel in dashboard["panels"]:
                target = panel["targets"][0]
                queries.append(dict(target, refId=str(panel["id"]), instant=True, range=False))
            require(len(queries) == len(expected["panels"]), uid)
            body = {"from": "now-1h", "to": "now", "queries": queries}
            results = client.post("/api/ds/query", json=body).raise_for_status().json()["results"]
            require(len(results) == len(queries) and all(r.get("status") == 200 for r in results.values()), uid)
            print(uid, len(queries), "requêtes OK")


def resources(seconds):
    marker = json.loads((STATE / "monitoring.json").read_text(encoding="utf-8"))
    supervisor = psutil.Process(marker["pid"])
    require(str(ROOT / "monitoring/runner.py") in supervisor.cmdline(), "Superviseur")
    children = [supervisor] + supervisor.children(recursive=True)
    ports = set()
    for process in children:
        for conn in process.net_connections(kind="tcp"):
            require(conn.laddr.ip in ("127.0.0.1", "::1"), "Interface hors boucle locale")
            if conn.raddr:
                require(conn.raddr.ip in ("127.0.0.1", "::1"), "Destination externe")
            if conn.status == psutil.CONN_LISTEN:
                ports.add(conn.laddr.port)
    require(ports.issuperset({3000, 9090, 9108}), "Ports")
    print("Écoutes locales", sorted(ports), "Processus", len(children), flush=True)
    if seconds:
        start = time.monotonic()
        initial = sum(sum(p.cpu_times()[:2]) for p in children)
        rss = []
        while time.monotonic() - start < seconds:
            rss.append(sum(p.memory_info().rss for p in children) / 1048576)
            time.sleep(1)
        cpu = sum(sum(p.cpu_times()[:2]) for p in children) - initial
        percent = 100 * cpu / (time.monotonic() - start) / psutil.cpu_count()
        print("CPU machine %", round(percent, 3), "RSS moyen MiB", round(sum(rss) / len(rss), 1),
              "RSS max MiB", round(max(rss), 1), "échantillons", len(rss))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seconds", type=int, choices=(0, 30, 60), default=0)
    args = parser.parse_args()
    try:
        prometheus()
        grafana()
        resources(args.seconds)
    except Exception as exc:
        sys.exit(type(exc).__name__ + (" " + str(exc) if type(exc) is RuntimeError else ""))
