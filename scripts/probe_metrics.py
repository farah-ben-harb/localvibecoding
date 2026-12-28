"""Vérification ponctuelle du callback natif et des contrôles IAM."""
import http.client
import sys
import time

from prometheus_client.parser import text_string_to_metric_families

from check_gateway import CHAT, TEST, request
from diagnose_agents import Monitor, check_access, exclusive_run, memory, temporary_key
from gateway import master_key
from vault import read


def metrics(key=None):
    headers = {"Authorization": "Bearer " + key} if key else {}
    conn = http.client.HTTPConnection("127.0.0.1", 4000, timeout=8)
    try:
        conn.request("GET", "/metrics", headers=headers)
        response = conn.getresponse()
        print("GET /metrics", response.status, flush=True)
        if response.status != 200:
            return response.status
        raw = response.read(1024 * 1024)
        if key and key.encode() in raw:
            raise RuntimeError("Donnée sensible")
        for family in text_string_to_metric_families(raw.decode()):
            if family.name.startswith("litellm_"):
                samples = [s for s in family.samples if s.name.endswith(("_total", "_count"))]
                names = {name for s in samples for name in s.labels}
                if names - {"requested_model"}:
                    raise RuntimeError("Labels inattendus")
                print(family.name, len(samples), sum(s.value for s in samples), flush=True)
        return response.status
    finally:
        conn.close()


def main():
    with exclusive_run(), temporary_key("metrics", "phase8") as alias:
        if metrics() not in (401, 403):
            raise RuntimeError("IAM")
        key = read(alias)
        if metrics(key) not in (401, 403):
            raise RuntimeError("Accès métriques trop large")
        if metrics(master_key()) != 200:
            raise RuntimeError("Accès administratif aux métriques")
        check_access(alias, CHAT)
        if memory() < 3072:
            raise MemoryError
        with Monitor() as monitor:
            status, chunks, elapsed = request(CHAT, key, dict(TEST, stream=True, stream_options={"include_usage": True}))
        if monitor.critical or status != 200:
            raise RuntimeError("Inférence")
        print("Streaming", status, "fragments visibles", chunks, "ms", round(elapsed, 2), monitor.metrics(), flush=True)
        time.sleep(6)
        metrics(master_key())


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(type(exc).__name__)
