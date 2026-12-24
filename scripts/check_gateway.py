"""Vérification locale sans affichage des en-têtes ou du contenu des conversations."""
import argparse
import http.client
import json
import statistics
import sys
import time

if __package__:
    from .gateway import ALIASES, HOST, PORT, master_key
else:
    from gateway import ALIASES, HOST, PORT, master_key

CHAT = "/v1/chat/completions"
TEST = {
    "model": "local-qwen-1.7b",
    "messages": [{"role": "user", "content": "Réponds uniquement par OK."}],
    "temperature": 0, "max_tokens": 16, "reasoning_effort": "none", "stream": False,
}


def request(path, key=None, payload=None, port=PORT):
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    data = json.dumps(payload).encode() if payload is not None else None
    conn = http.client.HTTPConnection(HOST, port, timeout=180 if data else 5)
    start = time.perf_counter()
    try:
        conn.request("POST" if data else "GET", path, data, headers)
        result = conn.getresponse()
        if result.status != 200:
            return result.status, None, None
        if path == CHAT and payload.get("stream"):
            value = parse_stream(result)
        else:
            raw = result.read()
            value = raw if path == "/health/liveliness" else json.loads(raw)
        return result.status, value, (time.perf_counter() - start) * 1000
    finally:
        conn.close()


def parse_stream(lines):
    chunks = 0
    for line in lines:
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            if chunks:
                return chunks
            break
        for choice in json.loads(data)["choices"]:
            if choice["delta"].get("content"):
                chunks += 1
    raise ValueError("Flux incomplet")


def verify(path, label, key=None, payload=None, expected=(200,)):
    status, value, _ = request(path, key, payload)
    print(label, status, flush=True)
    if status not in expected:
        raise RuntimeError("Statut inattendu")
    return value


def measure(key):
    direct = {"model": "qwen3:1.7b", "messages": TEST["messages"], "think": False,
              "stream": False, "options": {"temperature": 0, "num_predict": 16}}
    differences = []
    for index in range(7):
        readings = {}
        for route in (("direct", "proxy") if index % 2 == 0 else ("proxy", "direct")):
            if route == "direct":
                status, result, ms = request("/api/chat", payload=direct, port=11434)
                if status != 200 or not result["done"]:
                    raise RuntimeError("Ollama")
                text = result["message"]["content"]
                tokens = result["eval_count"]
                engine = result["total_duration"] / 1e6
            else:
                status, result, ms = request(CHAT, key, TEST)
                if status != 200:
                    raise RuntimeError("LiteLLM")
                text = result["choices"][0]["message"]["content"]
                tokens = result["usage"]["completion_tokens"]
            readings[route] = (ms, text, tokens)
        a, b = readings["direct"], readings["proxy"]
        if a[1:] != b[1:]:
            raise ValueError("Réponses différentes")
        if index == 0:
            print("Préchauffage terminé", flush=True)
            continue
        print(f"{index} direct={a[0]:.2f} moteur={engine:.2f} proxy={b[0]:.2f} "
              f"écart={b[0]-a[0]:.2f} ms tokens={a[2]}", flush=True)
        differences.append(b[0]-a[0])
    print(f"Écart médian {statistics.median(differences):.2f} ms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--measure", action="store_true")
    args = parser.parse_args()
    key = master_key()
    verify("/health/liveliness", "Santé")
    models = verify("/v1/models", "Modèles", key)
    if {item["id"] for item in models["data"]} != ALIASES:
        raise ValueError("Alias inattendus")
    if args.full:
        for path, data in (("/v1/models", None), (CHAT, TEST)):
            verify(path, path + " sans clé", payload=data, expected=(401, 403))
            verify(path, path + " clé invalide", "sk-invalid", data, (401, 403))
        value = verify(CHAT, "Conversation", key, TEST)
        if not value["choices"][0]["message"]["content"]:
            raise ValueError("Réponse vide")
        chunks = verify(CHAT, "Streaming", key, dict(TEST, stream=True))
        print("Fragments visibles", chunks)
    if args.measure:
        measure(key)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Échec", type(error).__name__, file=sys.stderr)
        sys.exit(1)
