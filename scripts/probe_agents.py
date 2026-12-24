"""Vérification réelle des deux protocoles sans exécution de code produit."""
import http.client
import json
import sys
import time

from agent_protocol import CHAT, MESSAGES
from vault import read


def send(path, key, payload):
    headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
    if key:
        headers["Authorization"] = "Bearer " + key
    conn = http.client.HTTPConnection("127.0.0.1", 4000, timeout=160)
    start = time.monotonic()
    try:
        conn.request("POST", path, json.dumps(payload), headers)
        response = conn.getresponse()
        if response.status != 200:
            return response.status, None
        if payload.get("stream"):
            events = [json.loads(line[5:]) for line in response if line.startswith(b"data:")
                      and line[5:].strip() != b"[DONE]"]
            return 200, events
        return 200, json.loads(response.read())
    finally:
        conn.close()
        print("Durée", round(time.monotonic() - start, 2), flush=True)


def probe(path, profile, model):
    key = read(profile)
    anth = path == MESSAGES
    prompt = {"role": "user", "content": "What is my secret number? Use the get_number tool to look it up. Reply with the number only."}
    payload = {"model": model, "messages": [prompt], "max_tokens": 96, "temperature": 0}
    for label, credential in (("absente", None), ("invalide", "sk-invalid")):
        print(label, send(path, credential, payload)[0], flush=True)
    other = "local-qwen-1.7b" if anth else "local-qwen-4b"
    print("interdit", send(path, key, dict(payload, model=other))[0], flush=True)
    status, result = send(path, key, dict(payload, stream=True,
                                          messages=[{"role": "user", "content": "Say OK."}]))
    print("flux", status, len(result or []), "fin", any(e.get("type") == "message_stop" or
          any(c.get("finish_reason") for c in e.get("choices", [])) for e in result or []), flush=True)
    spec = {"name": "get_number", "description": "Get the number", "input_schema" if anth else "parameters":
            {"type": "object", "properties": {}, "required": []}}
    payload["tools"] = [spec if anth else {"type": "function", "function": spec}]
    status, result = send(path, key, payload)
    print("outil", status, "usage", (result or {}).get("usage", {}).get("input_tokens" if anth else "prompt_tokens"), flush=True)
    if not result:
        return
    if anth:
        calls = [b for b in result["content"] if b["type"] == "tool_use"]
        assistant = {"role": "assistant", "content": result["content"]}
    else:
        assistant = result["choices"][0]["message"]
        calls = assistant.get("tool_calls") or []
        assistant = {"role": "assistant", "content": assistant.get("content"), "tool_calls": calls}
    print("appels", len(calls), flush=True)
    if len(calls) != 1:
        return
    call = calls[0]
    if (call if anth else call["function"])["name"] != "get_number":
        return
    # L’unique outil de test renvoie une constante, sans accès au système.
    output = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call["id"],
                                           "content": "37"}]} if anth else {
        "role": "tool", "tool_call_id": call["id"], "content": "37"}
    payload["messages"] += [assistant, output]
    status, result = send(path, key, payload)
    text = "" if not result else (result["content"][0].get("text", "") if anth else
                                   result["choices"][0]["message"].get("content") or "")
    print("retour", status, "valeur correcte", text.strip() == "37", flush=True)


def messages_quota():
    from iam import issue, revoke
    from uuid import uuid4

    model = "local-qwen-4b"
    key = issue("test-messages-" + uuid4().hex, model, 10, 1)
    try:
        body = {"model": model, "messages": [{"role": "user", "content": "Reply only OK."}],
                "max_tokens": 16}
        status, _ = send(MESSAGES, key, body)
        print("TPM Messages", status)
        if status != 429:
            raise RuntimeError("Quota non vérifié")
    finally:
        revoke(key)


if __name__ == "__main__":
    try:
        if sys.argv[1] == "opencode":
            probe(CHAT, "opencode", "local-qwen-1.7b")
        elif sys.argv[1] == "claude-code":
            probe(MESSAGES, "claude-code", "local-qwen-4b")
        elif sys.argv[1] == "quota":
            messages_quota()
        else:
            raise ValueError("Profil inconnu")
    except Exception as error:
        print(type(error).__name__)
        sys.exit(1)
