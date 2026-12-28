"""Formats textuels autorisés sur les deux API du laboratoire."""
import json
import re
from pathlib import Path
from time import time

CHAT = "/v1/chat/completions"
MESSAGES = "/v1/messages"
LIMIT = 256
FIELDS = {"model", "messages", "stream", "temperature", "max_tokens", "tools"}


def blocks(value, anthropic):
    if isinstance(value, str):
        return True
    if not isinstance(value, list) or not value:
        return False
    for block in value:
        if not isinstance(block, dict):
            return False
        kind = block.get("type")
        if kind == "text" and isinstance(block.get("text"), str):
            if block.keys() - {"type", "text", "cache_control"}:
                return False
        elif anthropic and kind == "tool_use" and isinstance(block.get("input"), dict):
            if block.keys() - {"type", "id", "name", "input"}:
                return False
        elif anthropic and kind == "tool_result" and blocks(block.get("content"), False):
            if block.keys() - {"type", "tool_use_id", "content", "is_error", "cache_control"}:
                return False
        else:
            return False
    return True


def allowed_message(message, anthropic):
    if not isinstance(message, dict):
        return False
    role = message.get("role")
    if role not in ("system", "user", "assistant", "tool"):
        return False
    if anthropic and role not in ("user", "assistant"):
        return False
    if message.keys() - {"role", "content", "tool_calls", "tool_call_id", "name"}:
        return False
    if "tool_calls" in message:
        if role != "assistant" or anthropic or not isinstance(message["tool_calls"], list):
            return False
        if not all(isinstance(t, dict) and t.get("type") == "function" for t in message["tool_calls"]):
            return False
        if message.get("content") is None:
            return True
    return blocks(message.get("content"), anthropic)


def prepare(body, path, aliases):
    data = json.loads(body)
    anthropic = path == MESSAGES
    fields = FIELDS | ({"system", "metadata", "stop_sequences", "output_config"} if anthropic else
                       {"reasoning_effort", "stream_options", "tool_choice", "top_p", "max_completion_tokens"})
    if not isinstance(data, dict) or data.keys() - fields or data.get("model") not in aliases:
        raise ValueError("Format interdit")
    if type(data.get("stream", False)) is not bool:
        raise ValueError("Streaming invalide")
    if "stream_options" in data:
        options = data["stream_options"]
        if not isinstance(options, dict) or options.keys() - {"include_usage"}:
            raise ValueError("Options de streaming interdites")
        if type(options.get("include_usage", False)) is not bool:
            raise ValueError("Compteurs de streaming invalides")
    messages = data.get("messages")
    if anthropic and isinstance(messages, list):
        config = data.pop("output_config", {})
        if not isinstance(config, dict) or config.keys() - {"effort"}:
            raise ValueError("Format de sortie interdit")
        # Claude Code peut ajouter un message system après le message utilisateur.
        system = data.get("system", [])
        if isinstance(system, str):
            system = [{"type": "text", "text": system}]
        for item in messages:
            if item.get("role") == "system":
                if not isinstance(item.get("content"), str):
                    raise ValueError("Message système invalide")
                system.append({"type": "text", "text": item["content"]})
        data["system"] = system
        data["messages"] = messages = [m for m in messages if m.get("role") != "system"]
    if not isinstance(messages, list) or not messages or not all(allowed_message(m, anthropic) for m in messages):
        raise ValueError("Message interdit")
    if anthropic and data.get("system") and not blocks(data["system"], True):
        raise ValueError("Système interdit")
    tools = data.get("tools", [])
    if not isinstance(tools, list) or len(tools) > 32:
        raise ValueError("Outils invalides")
    for tool in tools:
        if anthropic:
            if tool.keys() - {"name", "description", "input_schema", "cache_control"}:
                raise ValueError("Outil distant")
            spec = tool
        else:
            if tool.get("type") != "function" or tool.keys() - {"type", "function"}:
                raise ValueError("Outil distant")
            spec = tool["function"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", spec["name"]):
            raise ValueError("Nom d’outil invalide")
    if data.get("reasoning_effort", "none") != "none":
        raise ValueError("Thinking désactivé")
    limit = data.pop("max_completion_tokens", data.get("max_tokens", LIMIT))
    if type(limit) is not int or limit < 1:
        raise ValueError("Limite invalide")
    data["max_tokens"] = min(limit, LIMIT)
    if not anthropic:
        data["reasoning_effort"] = "none"
    else:
        data.pop("metadata", None)
    return data


def measurement(path, data, status, target, **metrics):
    system = data.get("system", "")
    if path == CHAT and data:
        system = []
        for message in data["messages"]:
            if message["role"] == "system":
                content = message["content"]
                system.extend([content] if isinstance(content, str) else content)
    row = {"time": time(), "route": path, "model": data.get("model"), "status": status,
           "system_chars": len(system) if isinstance(system, str) else sum(
               len(b if isinstance(b, str) else b.get("text", "")) for b in system),
           "tools": len(data.get("tools", [])), **metrics}
    with Path(target).open("a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")


def visible_event(line):
    """Un événement d’en-tête ou de métadonnées ne représente pas un token."""
    if not line.startswith(b"data:") or line[5:].strip() == b"[DONE]":
        return False
    try:
        event = json.loads(line[5:])
        if event.get("type") == "content_block_delta":
            return bool(event["delta"].get("text") or event["delta"].get("partial_json"))
        for choice in event.get("choices", []):
            delta = choice.get("delta") or {}
            if delta.get("content") or delta.get("tool_calls"):
                return True
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    return False
