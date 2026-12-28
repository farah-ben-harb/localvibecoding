"""Client REST en lecture seule. Aucun texte provenant des utilisateurs GitHub en sortie."""
import asyncio
import json
import re
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict, Field

from scripts.vault import read

REPOSITORY = "farah-ben-harb/localvibecoding"
ALLOWED = frozenset({REPOSITORY})
HOST = "api.github.com"
MAX_BYTES = 512 * 1024
TIMEOUT = 8
TOKEN_NAME = "mcp-github"
TOKEN_PATTERN = r"github_pat_[A-Za-z0-9_]{20,255}"


class Failure(Exception):
    """Seuls les codes constants sont transmis par la frontière MCP."""


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)


class Repository(Model):
    repository: str = Field(default=REPOSITORY, min_length=1, max_length=100)


class Listing(Repository):
    state: Literal["open", "closed", "all"] = "open"
    limit: int = Field(default=3, ge=1, le=5)


class Detail(Repository):
    number: int = Field(ge=1, le=2147483647)


class RepositoryInfo(Model):
    repository: Literal[REPOSITORY]
    private: bool
    open_items: int = Field(ge=0, le=2147483647)
    stars: int = Field(ge=0, le=2147483647)
    forks: int = Field(ge=0, le=2147483647)


class Item(Model):
    number: int = Field(ge=1, le=2147483647)
    state: Literal["open", "closed"]
    updated: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")


class Items(Model):
    items: list[Item] = Field(max_length=5)


class Issue(Item):
    comments: int = Field(ge=0, le=2147483647)
    locked: bool


class PullRequest(Issue):
    draft: bool
    merged: bool
    changed_files: int = Field(ge=0, le=2147483647)
    commits: int = Field(ge=0, le=2147483647)


def project(data):
    return Item(number=data["number"], state=data["state"], updated=data["updated_at"])


def project_result(name, args, data):
    if name == "get_repository_info":
        if data["full_name"] != args.repository:
            raise Failure("repository_denied")
        return RepositoryInfo(repository=args.repository, private=data["private"],
                              open_items=data["open_issues_count"], stars=data["stargazers_count"],
                              forks=data["forks_count"])
    if isinstance(args, Listing):
        if not isinstance(data, list):
            raise Failure("invalid_response")
        items = [project(x) for x in data if name != "list_github_issues" or "pull_request" not in x]
        return Items(items=items[:args.limit])
    if data["number"] != args.number or "pull_request" in data:
        raise Failure("invalid_response")
    fields = dict(project(data).model_dump(), comments=data["comments"], locked=data["locked"])
    if name == "get_issue_details":
        return Issue(**fields)
    return PullRequest(**fields, draft=data["draft"], merged=data["merged"],
                       changed_files=data["changed_files"], commits=data["commits"])


ROUTES = {"get_repository_info": "", "list_github_issues": "/issues", "get_issue_details": "/issues",
          "list_pull_requests": "/pulls", "get_pull_request_details": "/pulls"}


class GitHub:
    def __init__(self, *, private=False, transport=None):
        self.private = private
        self.transport = transport
        self.requests = 0
        self.status = None

    async def fetch(self, name, args):
        if args.repository not in ALLOWED:
            raise Failure("repository_denied")
        path = "/repos/" + args.repository + ROUTES[name]
        params = {}
        if isinstance(args, Listing):
            params = {"state": args.state, "per_page": args.limit}
        if isinstance(args, Detail):
            path += f"/{args.number}"
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28",
                   "Accept-Encoding": "identity", "User-Agent": "LocalVibeCoding-MCP"}
        if self.private:
            try:
                token = read(TOKEN_NAME)
            except Exception:
                raise Failure("credential_unavailable") from None
            if not re.fullmatch(TOKEN_PATTERN, token):
                raise Failure("credential_unavailable")
            headers["Authorization"] = "Bearer " + token
        self.status = None
        self.requests += 1
        try:
            data = await asyncio.wait_for(self.get(path, params, headers), TIMEOUT)
            return project_result(name, args, data)
        except (asyncio.TimeoutError, httpx.TimeoutException):
            raise Failure("timeout") from None
        except httpx.HTTPError:
            raise Failure("network_error") from None
        except (ValueError, KeyError, TypeError, RecursionError):
            raise Failure("invalid_response") from None

    async def get(self, path, params, headers):
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=TIMEOUT,
                                     transport=self.transport) as client:
            async with client.stream("GET", "https://" + HOST + path, params=params, headers=headers) as response:
                self.status = response.status_code
                if self.status != 200:
                    raise Failure(f"http_{self.status}")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise Failure("invalid_response")
                data = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=16384):
                    data.extend(chunk)
                    if len(data) > MAX_BYTES:
                        raise Failure("response_too_large")
                return json.loads(data)
