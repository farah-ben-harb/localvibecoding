"""Vues documentaires approuvées, indépendantes du répertoire de travail du client."""
import hashlib
import stat
from pathlib import Path

from pydantic import Field

from mcp_servers.github import Failure, Model
from scripts.vault import ROOT

DOCS = ROOT / "docs" / "mcp"
APPROVED = {
    "overview.md": "99a75b7611e5fe6d4865480971418e8a9022daea5c0d55349855a34c0b13df75",
    "operations.md": "0bc98d7d64ca00994b7259c78aecc1c8592cf98264bb0027f00a9571a9fd631d",
}
MAX_DOCUMENT = 2048


class DocumentInput(Model):
    path: str = Field(min_length=1, max_length=64)


class Document(Model):
    path: str
    text: str = Field(max_length=MAX_DOCUMENT)
    revision: str = Field(pattern=r"^[a-f0-9]{8}$")


class Summary(Model):
    project: str
    model: str
    gateway: str
    documents: list[str]
    revision: str = Field(pattern=r"^[a-f0-9]{8}$")


def document(path):
    if path not in APPROVED:
        raise Failure("path_denied")
    file = DOCS / path
    for node in (DOCS.parent, DOCS, file):
        info = node.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise Failure("path_denied")
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or file.resolve() != file:
        raise Failure("path_denied")
    with file.open("rb") as stream:
        raw = stream.read(MAX_DOCUMENT + 1)
    if len(raw) > MAX_DOCUMENT:
        raise Failure("response_too_large")
    raw = raw.replace(b"\r\n", b"\n")
    digest = hashlib.sha256(raw).hexdigest()
    if digest != APPROVED[path]:
        raise Failure("untrusted_document")
    return Document(path=path, text=raw.decode("utf-8"), revision=digest[:8])


def summary():
    return Summary(project="localvibecoding-lab", model="local-qwen-1.7b", gateway="LiteLLM",
                   documents=list(APPROVED), revision=document("overview.md").revision)
