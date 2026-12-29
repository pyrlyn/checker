from __future__ import annotations

import base64
import binascii
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Protocol
from .model import Repo, get_string, mapping, sequence


class AccessError(RuntimeError):
    """An API request or its returned evidence cannot be verified."""


class Api(Protocol):
    def get(self, path: str) -> object: ...


@dataclass(frozen=True)
class Github:
    token: str | None = field(repr=False)
    timeout: int = 20
    exhausted: threading.Event = field(default_factory=threading.Event, repr=False, compare=False)

    def get(self, path: str) -> object:
        if self.exhausted.is_set():
            raise AccessError("GitHub API rate limit exhausted; remaining checks unverified")
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "pyrlyn-checker",
                   "X-GitHub-Api-Version": "2026-03-10" if path.endswith("/pulls/creation-cap") else "2022-11-28"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        request = urllib.request.Request("https://api.github.com/" + path.lstrip("/"), headers=headers, method="GET")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read(32 * 1024 * 1024 + 1)
                if len(raw) > 32 * 1024 * 1024:
                    raise AccessError("API response too large")
            value: object = json.loads(raw)
            return value
        except urllib.error.HTTPError as exc:
            if exc.code == 429 or exc.code == 403 and exc.headers.get("x-ratelimit-remaining") == "0":
                self.exhausted.set()
            raise AccessError(f"GET {path.split('?')[0]}: HTTP {exc.code}") from exc
        except (OSError, ValueError) as exc:
            raise AccessError(f"GET {path.split('?')[0]}: unavailable or invalid JSON") from exc


def pages(api: Api, path: str) -> list[object]:
    result: list[object] = []
    sep = "&" if "?" in path else "?"
    for page in range(1, 101):
        batch = sequence(api.get(f"{path}{sep}per_page=100&page={page}"))
        result.extend(batch)
        if len(batch) < 100:
            return result
    raise AccessError("Pagination exceeded 100 pages; audit incomplete")


def discover(api: Api, org: str) -> list[Repo]:
    repos: list[Repo] = []
    seen: set[str] = set()
    for value in pages(api, f"orgs/{org}/repos?type=all&sort=full_name"):
        item = mapping(value)
        name = get_string(item, "full_name")
        if name.partition("/")[0].casefold() != org.casefold():
            raise AccessError("Unexpected repository owner in organization response")
        if name.casefold() in seen:
            raise AccessError("Duplicate repository in paginated response; retry")
        seen.add(name.casefold())
        archived = item.get("archived")
        if not isinstance(archived, bool):
            raise AccessError("Missing archived metadata")
        repos.append(Repo(name, get_string(item, "default_branch"),
                          get_string(item, "visibility"), archived))
    return sorted(repos, key=lambda r: r.full_name.casefold())


class Snapshot(Protocol):
    sha: str
    def paths(self) -> set[str]: ...
    def all_paths(self) -> set[str]: ...
    def read(self, path: str) -> str: ...


@dataclass
class GitHubSnapshot:
    api: Api
    repo: str
    sha: str
    blobs: dict[str, tuple[str, int]]
    cache: dict[str, str] = field(default_factory=dict)
    tracked_paths: set[str] = field(default_factory=set)

    @classmethod
    def open(cls, api: Api, repo: Repo) -> GitHubSnapshot:
        base = f"repos/{repo.full_name}"
        ref = urllib.parse.quote(repo.default_branch, safe="")
        commit = mapping(api.get(f"{base}/commits/{ref}"))
        sha = get_string(commit, "sha")
        tree = mapping(mapping(commit["commit"])["tree"])
        tree_id = get_string(tree, "sha")
        response = mapping(api.get(f"{base}/git/trees/{tree_id}?recursive=1"))
        if response.get("truncated") is not False:
            raise AccessError("Git tree incomplete or truncated")
        files: dict[str, tuple[str, int]] = {}
        tracked: set[str] = set()
        for value in sequence(response["tree"]):
            row = mapping(value)
            tracked.add(get_string(row, "path"))
            if row.get("type") != "blob" or row.get("mode") == "120000":
                continue
            size = row.get("size")
            if not isinstance(size, int):
                raise AccessError("Blob size unavailable")
            files[get_string(row, "path")] = (get_string(row, "sha"), size)
        if not tracked:
            raise AccessError("Empty Git tree; no content evidence")
        return cls(api, repo.full_name, sha, files, tracked_paths=tracked)

    def paths(self) -> set[str]:
        return set(self.blobs)

    def all_paths(self) -> set[str]:
        return self.tracked_paths or self.paths()

    def read(self, path: str) -> str:
        if path in self.cache:
            return self.cache[path]
        blob, size = self.blobs[path]
        if size > 1024 * 1024:
            raise AccessError(f"{path}: exceeds 1 MiB text inspection limit")
        response = mapping(self.api.get(f"repos/{self.repo}/git/blobs/{blob}"))
        if response.get("encoding") != "base64":
            raise AccessError(f"{path}: unsupported blob encoding")
        try:
            raw = base64.b64decode(get_string(response, "content").replace("\n", ""), validate=True)
            if len(raw) != size:
                raise AccessError(f"{path}: blob size mismatch")
            result = raw.decode("utf-8")
            self.cache[path] = result
            return result
        except (UnicodeError, binascii.Error) as exc:
            raise AccessError(f"{path}: invalid UTF-8 or base64") from exc
