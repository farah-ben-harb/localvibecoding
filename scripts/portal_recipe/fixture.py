"""Contrats locaux de la qualification de débit. Aucun moteur de génération."""

import asyncio
import hmac
import json
import threading
import time

from starlette.responses import JSONResponse, Response, StreamingResponse

from portal.store import MODELS

CHAT = "/v1/chat/completions"
RESPONSES = "/v1/responses"
MESSAGES = "/v1/messages"
ROUTES = {("POST", CHAT), ("POST", MESSAGES)}
BACKENDS = dict(zip(MODELS, ("fixture-small", "fixture-large"), strict=True))
USAGE = {"prompt_tokens": 8, "completion_tokens": 24, "total_tokens": 32}


def prompt(model):
    return {
        "model": model,
        "messages": [{"role": "user", "content": "fixture"}],
        "max_tokens": 24,
        "stream": False,
    }


async def agent_body(request):
    if (request.method, request.url.path) not in ROUTES:
        return None
    if request.headers.get("content-type") != "application/json":
        return None
    if request.headers.get("content-length") not in {
        str(len(json.dumps(prompt(model), separators=(",", ":")))) for model in MODELS
    }:
        return None
    try:
        body = await request.json()
    except ValueError:
        return None
    return body if any(body == prompt(model) for model in MODELS) else None


class Fixture:
    def __init__(self, credential, guard):
        self.credential = credential
        self.guard = guard
        self.calls = []
        self.rejections = []
        self.routes = []
        self.allow_stream = False
        self.completed = threading.Event()
        self.hold = threading.Event()
        self.entered = threading.Event()

    async def respond(self, request):
        self.calls.append(None)
        auth = request.headers.getlist("authorization")
        if self.guard.low.is_set():
            return Response(status_code=503)
        if (
            request.method != "POST"
            or request.url.path not in (CHAT, RESPONSES)
            or request.url.query
        ):
            self.rejections.append("route")
            return Response(status_code=403)
        if len(auth) != 1 or not hmac.compare_digest(
            auth[0].encode(), ("Bearer " + self.credential).encode()
        ):
            self.rejections.append("authentification")
            return Response(status_code=403)
        try:
            payload = await request.json()
            model = payload["model"]
        except (ValueError, KeyError, TypeError):
            return Response(status_code=400)
        if model not in BACKENDS.values() or (
            payload.get("stream") and not self.allow_stream
        ):
            self.rejections.append(
                "modèle" if model not in BACKENDS.values() else "stream"
            )
            return Response(status_code=403)
        self.calls[-1] = model
        self.routes.append(request.url.path)
        if self.hold.is_set():
            self.entered.set()
            end = time.monotonic() + 6
            while self.hold.is_set():
                if self.guard.low.is_set() or time.monotonic() >= end:
                    return Response(status_code=503)
                await asyncio.sleep(0.02)
        if payload.get("stream") and request.url.path == CHAT:
            return StreamingResponse(self.stream(model), media_type="text/event-stream")
        if request.url.path == RESPONSES:
            return JSONResponse(
                {
                    "id": f"resp_fixture_{len(self.calls)}",
                    "object": "response",
                    "created_at": int(time.time()),
                    "status": "completed",
                    "model": model,
                    "output": [
                        {
                            "id": "msg_fixture",
                            "type": "message",
                            "role": "assistant",
                            "status": "completed",
                            "content": [
                                {
                                    "type": "output_text",
                                    "text": "fixture",
                                    "annotations": [],
                                }
                            ],
                        }
                    ],
                    "usage": {
                        "input_tokens": USAGE["prompt_tokens"],
                        "output_tokens": USAGE["completion_tokens"],
                        "total_tokens": USAGE["total_tokens"],
                    },
                }
            )
        return JSONResponse(
            {
                "id": f"chatcmpl-fixture-{len(self.calls)}",
                "object": "chat.completion",
                "created": int(time.time()),
                "model": model,
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "fixture"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": USAGE,
            }
        )

    async def stream(self, model):
        self.completed.clear()
        base = {
            "id": "chatcmpl-fixture",
            "object": "chat.completion.chunk",
            "model": model,
            "created": int(time.time()),
        }
        for content in ("first", "second"):
            chunk = {
                **base,
                "choices": [
                    {"index": 0, "delta": {"content": content}, "finish_reason": None}
                ],
            }
            yield "data: " + json.dumps(chunk) + "\n\n"
            await asyncio.sleep(0.7)
        end = {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}
        yield "data: " + json.dumps(end) + "\n\n"
        yield "data: " + json.dumps({**base, "choices": [], "usage": USAGE}) + "\n\n"
        self.completed.set()
        yield "data: [DONE]\n\n"
