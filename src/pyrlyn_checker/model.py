from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Literal, Mapping, cast

import yaml
from yaml.nodes import MappingNode, Node

Status = Literal["PASS", "FAIL", "UNKNOWN", "SKIP"]


class ConfigError(ValueError):
    """Invalid checker configuration."""


class UniqueLoader(yaml.SafeLoader):
    """Reject duplicate keys; parse YAML 1.2 booleans (GitHub's 'on' is a key)."""

    def construct_mapping(self, node: MappingNode, deep: bool = False) -> dict[object, object]:
        self.flatten_mapping(node)
        out: dict[object, object] = {}
        construct = cast(Callable[[Node, bool], object], self.construct_object)
        for key_node, value_node in node.value:
            key: object = construct(key_node, deep)
            try:
                if key in out:
                    raise ConfigError(f"Duplicate YAML key: {key!r}")
                out[key] = construct(value_node, deep)
            except TypeError as exc:
                raise ConfigError("Unhashable YAML key") from exc
        return out


UniqueLoader.yaml_implicit_resolvers = {
    initial: [(tag, pattern) for tag, pattern in rules if tag != "tag:yaml.org,2002:bool"]
    for initial, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
for initial in "tTfF":
    UniqueLoader.yaml_implicit_resolvers.setdefault(initial, []).append(
        ("tag:yaml.org,2002:bool", re.compile(r"^(?:true|false|True|False|TRUE|FALSE)$"))
    )


def load_yaml(text: str) -> object:
    try:
        return yaml.load(text, Loader=UniqueLoader)
    except (yaml.YAMLError, RecursionError) as exc:
        raise ConfigError(f"Invalid YAML: {exc}") from exc


def mapping(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or not all(isinstance(k, str) for k in value):
        raise ValueError("Expected a string-keyed mapping")
    return dict(value)


def sequence(value: object) -> list[object]:
    if not isinstance(value, list):
        raise ValueError("Expected a list")
    return list(value)


def string(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Expected string")
    return value


def get_string(obj: Mapping[str, object], key: str) -> str:
    return string(obj[key])


NAME = re.compile(r"^[A-Za-z0-9_.-]+$")
ORG = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


@dataclass(frozen=True)
class Config:
    organization: str
    exclude: tuple[str, ...]
    visibility: Literal["public"] = "public"

    @classmethod
    def parse(cls, text: str) -> Config:
        try:
            data = mapping(load_yaml(text))
            if set(data) - {"organization", "exclude", "visibility"}:
                raise ConfigError("Allowed keys: organization, visibility, exclude")
            org = get_string(data, "organization")
            if not ORG.fullmatch(org):
                raise ConfigError("Invalid organization")
            if data.get("visibility", "public") != "public":
                raise ConfigError("visibility must be public")
            names: list[str] = []
            for entry in sequence(data.get("exclude", [])):
                name = string(entry)
                if "/" in name:
                    owner, _, name = name.partition("/")
                    if owner.casefold() != org.casefold():
                        raise ConfigError("Excluded repository must belong to organization")
                if not NAME.fullmatch(name) or name in {".", ".."}:
                    raise ConfigError(f"Invalid excluded repository: {name!r}")
                name = name.casefold()
                if name in names:
                    raise ConfigError(f"Duplicate excluded repository: {name}")
                names.append(name)
            return cls(org, tuple(names))
        except (KeyError, ValueError) as exc:
            raise ConfigError(str(exc)) from exc

    @classmethod
    def read(cls, path: Path) -> Config:
        return cls.parse(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class Repo:
    full_name: str
    default_branch: str
    visibility: str
    archived: bool


@dataclass(frozen=True)
class Finding:
    check: str
    status: Status
    message: str
    evidence: tuple[str, ...] = ()


@dataclass(frozen=True)
class Report:
    repository: str
    ref: str
    sha: str | None
    archived: bool
    findings: tuple[Finding, ...]
    visibility: str = "unknown"
