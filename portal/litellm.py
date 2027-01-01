"""Client d’administration LiteLLM 1.115.0. Aucun chemin d’inférence."""

import json
import math
import re
import ssl
import time
from datetime import datetime
from pathlib import Path

import httpx

from .activity import daily_activity
from .gateway import Unavailable, Uncertain
from .store import MODELS, digest

ADMIN_ORIGIN = "https://127.0.0.1:4102"
AGENT_ORIGIN = "http://127.0.0.1:4103"
ROLE = "internal_user_viewer"
ROUTES = frozenset(
    {
        ("GET", "/v2/user/info"),
        ("POST", "/user/new"),
        ("POST", "/user/update"),
        ("GET", "/key/list"),
        ("POST", "/key/generate"),
        ("POST", "/key/delete"),
        ("GET", "/user/daily/activity"),
    }
)
MAX_BYTES = 2 * 1024 * 1024
MAX_LIFETIME = 900


def identity(owner):
    if not isinstance(owner, str) or not re.fullmatch("[a-f0-9]{32}", owner):
        raise Uncertain
    return "portal-" + owner


def checked_alias(alias):
    if not isinstance(alias, str) or not re.fullmatch("portal-[a-f0-9]{32}", alias):
        raise Uncertain
    return alias


def policy(user):
    models = user["models"]
    if (
        user["role"] != "student"
        or not user["enabled"]
        or not models
        or len(models) != len(set(models))
        or not set(models) <= set(MODELS)
        or type(user["rpm"]) is not int
        or not 1 <= user["rpm"] <= 60
        or type(user["tpm"]) is not int
        or not 1 <= user["tpm"] <= 32768
    ):
        raise Uncertain
    return {
        "user_id": identity(user["id"]),
        "models": models,
        "rpm_limit": user["rpm"],
        "tpm_limit": user["tpm"],
    }


def matches(row, expected):
    return all(type(row.get(k)) is type(v) and row[k] == v for k, v in expected.items())


def expiry(row):
    value = row.get("expires")
    if not isinstance(value, str):
        raise Uncertain
    try:
        when = datetime.fromisoformat(value)
        if when.tzinfo is None:
            raise Uncertain
        return int(when.timestamp())
    except (ValueError, OverflowError, OSError):
        raise Uncertain from None


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise Uncertain
    return result


class LiteLLMClient:
    mode = "litellm"
    agent_origin = AGENT_ORIGIN

    def __init__(self, credential: str, *, ca_file: Path | None = None, transport=None, public_hosts=None):
        if public_hosts is not None:
            from .edge import validate_hosts

            portal, agents = public_hosts
            validate_hosts(portal, agents)
            self.portal_origin = "https://" + portal
            self.agent_origin = "https://" + agents
        if not isinstance(credential, str) or not re.fullmatch(
            r"[A-Za-z0-9._~-]{16,512}", credential
        ):
            raise ValueError("Identifiant de service invalide.")
        if transport is not None and not isinstance(transport, httpx.MockTransport):
            raise ValueError("Transport de test invalide.")
        self._credential = credential
        self._transport = transport
        self.source = "mock" if transport is not None else "litellm"
        self._tls = ssl.create_default_context(cafile=str(ca_file) if ca_file else None)

    def _request(self, method, path, fields, *, missing=False):
        if (method, path) not in ROUTES:
            raise Uncertain
        options = {"params": fields} if method == "GET" else {"json": fields}
        try:
            client = httpx.Client(
                base_url=ADMIN_ORIGIN,
                verify=self._tls,
                transport=self._transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(5, connect=2),
                headers={
                    "Authorization": "Bearer " + self._credential,
                    "Accept": "application/json",
                    "Accept-Encoding": "identity",
                },
            )
            with client, client.stream(method, path, **options) as response:
                if missing and response.status_code == 404:
                    return None
                if response.status_code != 200:
                    raise Uncertain
                if (
                    response.headers.get("content-type", "").split(";")[0]
                    != "application/json"
                ):
                    raise Uncertain
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise Uncertain
                body = bytearray()
                for chunk in response.iter_bytes(chunk_size=65536):
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise Uncertain
                result = json.loads(body, object_pairs_hook=unique_object)
                if not isinstance(result, dict):
                    raise Uncertain
                return result
        except (httpx.HTTPError, ValueError, OSError, RecursionError):
            raise Uncertain from None

    def _user(self, uid, *, missing=False):
        row = self._request("GET", "/v2/user/info", {"user_id": uid}, missing=missing)
        if row is not None and (
            row.get("user_id") != uid
            or row.get("user_role") != ROLE
            or row.get("teams") != []
            or row.get("user_email")
            or not isinstance(row.get("models"), list)
            or not row["models"]
            or any(model not in MODELS for model in row["models"])
            or len(set(row["models"])) != len(row["models"])
            or type(row.get("rpm_limit")) is not int
            or row["rpm_limit"] <= 0
            or type(row.get("tpm_limit")) is not int
            or row["tpm_limit"] <= 0
        ):
            raise Uncertain
        return row

    def activity(self, owner, start):
        return daily_activity(self._request, identity(owner), start)

    def confirm_identity(self, user):
        expected = policy(user)
        if not matches(self._user(expected["user_id"]), expected):
            raise Uncertain

    def sync_identity(self, user, *, provision=False):
        expected = policy(user)
        uid = expected["user_id"]
        row = self._user(uid, missing=provision)
        if row is None:
            result = self._request(
                "POST",
                "/user/new",
                {
                    **expected,
                    "user_role": ROLE,
                    "auto_create_key": False,
                    "send_invite_email": False,
                    "teams": [],
                },
            )
            if (
                result.get("user_id") != uid
                or result.get("key") != ""
                or result.get("token")
            ):
                raise Uncertain
        elif provision:
            # Une identité préexistante ne peut pas être adoptée sans preuve de provenance.
            raise Uncertain
        elif matches(row, expected):
            return
        else:
            self.require_no_live_key(user["id"])
            result = self._request("POST", "/user/update", expected)
            if result.get("user_id") != uid:
                raise Uncertain
        self.confirm_identity(user)

    def _list(self, criteria):
        result = self._request(
            "GET",
            "/key/list",
            {
                **criteria,
                "return_full_object": "true",
                "substring_matching": "false",
                "page": 1,
                "size": 100,
            },
        )
        rows = result.get("keys")
        if (
            not isinstance(rows, list)
            or len(rows) > 100
            or not matches(
                result,
                {
                    "total_count": len(rows),
                    "current_page": 1,
                    "total_pages": int(bool(rows)),
                },
            )
        ):
            raise Uncertain
        for row in rows:
            if not isinstance(row, dict) or not matches(row, criteria):
                raise Uncertain
        return rows

    def require_no_live_key(self, owner):
        for row in self._list({"user_id": identity(owner)}):
            if expiry(row) > time.time():
                raise Uncertain

    def _lookup(self, owner, alias):
        uid = identity(owner)
        rows = self._list({"key_alias": checked_alias(alias)})
        if not rows:
            return None
        row = rows[0]
        if len(rows) != 1 or row.get("user_id") != uid:
            raise Uncertain
        return row

    def lookup(self, owner, alias):
        return self._lookup(owner, alias) is not None

    def issue(self, user, alias, expires):
        expected = {
            **policy(user),
            "key_alias": checked_alias(alias),
            "max_parallel_requests": 1,
            "key_type": "llm_api",
        }
        self.require_no_live_key(user["id"])
        if self.lookup(user["id"], alias):
            raise Uncertain
        # LiteLLM démarre le délai à réception. Réserver une seconde de transit.
        seconds = expires - math.ceil(time.time()) - 1
        if not 0 < seconds <= MAX_LIFETIME:
            raise Unavailable
        result = self._request(
            "POST",
            "/key/generate",
            {
                **expected,
                "duration": f"{seconds}s",
                "auto_rotate": False,
            },
        )
        secret = result.get("key")
        if (
            not isinstance(secret, str)
            or not re.fullmatch(r"sk-[A-Za-z0-9_-]{16,256}", secret)
            or self._credential in secret
            or not matches(result, expected)
            or not time.time() < expiry(result) <= expires
            or result.get("token_id") != digest(secret)
        ):
            raise Uncertain
        row = self._lookup(user["id"], alias)
        if (
            row is None
            or not matches(row, expected)
            or expiry(row) != expiry(result)
            or row.get("token") != digest(secret)
            or (row.get("blocked") is not False and row.get("blocked") is not None)
            or row.get("auto_rotate") is not False
            or row.get("allowed_routes") != ["llm_api_routes"]
            or row.get("budget_fallbacks")
            or row.get("aliases")
        ):
            raise Uncertain
        return secret, expiry(row)

    def revoke(self, owner, alias):
        if not self.lookup(owner, alias):
            raise Uncertain
        result = self._request("POST", "/key/delete", {"key_aliases": [alias]})
        if result.get("deleted_keys") != [alias] or self.lookup(owner, alias):
            raise Uncertain

    def models(self, owner, alias):
        row = self._lookup(owner, alias)
        if (
            not row
            or expiry(row) <= time.time()
            or (row.get("blocked") is not False and row.get("blocked") is not None)
            or row.get("allowed_routes") != ["llm_api_routes"]
            or row.get("key_type") != "llm_api"
        ):
            raise Uncertain
        models = row.get("models")
        if (
            not isinstance(models, list)
            or not models
            or any(m not in MODELS for m in models)
        ):
            raise Uncertain
        return models
