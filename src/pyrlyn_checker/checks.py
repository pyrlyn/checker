from __future__ import annotations

import json
import posixpath
import re
import tomllib
from datetime import datetime, timezone
from typing import Callable
from urllib.parse import unquote

from .github import AccessError, Api, GitHubSnapshot, Snapshot, pages
from .model import Finding, Repo, Report, load_yaml, mapping, sequence

CHECKS = ("cue", "obsidian", "website", "external_pr")
CREATION_POLICIES = ("all", "collaborators_only")


def workflows(paths: set[str]) -> list[str]:
    return sorted(p for p in paths if re.fullmatch(r"\.github/workflows/[^/]+\.ya?ml", p))


def jobs(text: str) -> dict[str, object]:
    doc = mapping(load_yaml(text))
    if not doc.get("name") or "on" not in doc:
        raise ValueError("workflow requires name and triggers")
    return mapping(doc.get("jobs"))


def github_scope(snapshot: Snapshot, check: str) -> Finding | None:
    all_paths = snapshot.all_paths()
    if not all_paths:
        return Finding(check, "UNKNOWN", "Empty Git tree; cannot establish .github/ applicability")
    if not any(p.startswith(".github/") for p in all_paths):
        return Finding(check, "SKIP", "No tracked paths under .github/; check not applicable")
    return None


def cue(snapshot: Snapshot) -> Finding:
    if skipped := github_scope(snapshot, "cue"):
        return skipped
    paths = snapshot.paths()
    source = sorted(p for p in paths if p.startswith("ci/cue/") and p.endswith(".cue")
                    and "/cue.mod/" not in p)
    generated: list[str] = []
    for path in workflows(paths):
        text = snapshot.read(path)
        if not re.search(r"(?im)^#.*(?:generated.*\bcue\b|\bcue\b.*generated)", text):
            continue
        jobs(text)
        generated.append(path)
    issues: list[str] = []
    if not source:
        issues.append("no CUE workflow source under ci/cue/")
    if not generated:
        issues.append("no parseable CUE-generated workflow")
    if source and not any(re.search(r"(?m)^package\s+\w+", snapshot.read(p)) for p in source):
        issues.append("CUE sources contain no package declaration")
    if "ci/cue/gen.sh" not in paths:
        issues.append("missing ci/cue/gen.sh generation/check entry point")
    if "mise.toml" not in paths:
        issues.append("missing mise.toml")
    else:
        mise = tomllib.loads(snapshot.read("mise.toml"))
        if "cue" not in mapping(mise.get("tools", {})):
            issues.append("mise does not pin CUE")
        tasks = mapping(mise.get("tasks", {}))
        if not {"ci:gen", "ci:check"} <= set(tasks):
            issues.append("missing ci:gen or ci:check mise task")
    return Finding("cue", "FAIL" if issues else "PASS",
                   "; ".join(issues) if issues else "CUE source, tool pin, generation/check tasks and generated YAML present; generation parity not executed",
                   tuple(source[:5] + generated[:5]))


def obsidian(snapshot: Snapshot) -> Finding:
    tracked = snapshot.all_paths()
    if not tracked:
        return Finding("obsidian", "UNKNOWN", "Empty Git tree; cannot establish Markdown applicability")
    if not any(p.lower().endswith(".md") and posixpath.basename(p).casefold() != "readme.md" for p in tracked):
        return Finding("obsidian", "SKIP", "No tracked Markdown files other than README.md; check not applicable")
    paths = snapshot.paths()
    docs = sorted(p for p in paths if p.startswith("docs/") and p.lower().endswith(".md"))
    index = next((p for p in ("docs/Home.md", "docs/README.md", "docs/index.md", "docs/home.md") if p in paths), None)
    if len(docs) < 2 or index is None:
        return Finding("obsidian", "FAIL", "Need docs/ index and at least one additional Markdown note", tuple(docs[:5]))
    content = snapshot.read(index)
    body = re.sub(r"\A---\r?\n.*?\r?\n---\r?\n", "", content, flags=re.S)
    if len(body.split()) < 12 or not re.search(r"(?m)^#\s+\S", body):
        return Finding("obsidian", "FAIL", "Documentation index is a placeholder or lacks a heading", (index,))
    links = re.findall(r"\[[^\]\n]+\]\(([^)\s]+)", body)
    wiki = re.findall(r"\[\[([^\]|#]+)(?:[^\]]*)\]\]", body)
    linked: set[str] = set()
    broken: list[str] = []
    for target in links:
        target = unquote(target.split("#", 1)[0].split("?", 1)[0])
        if not target or re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", target) or target.startswith("/"):
            continue
        norm = posixpath.normpath(posixpath.join(posixpath.dirname(index), target))
        if norm.lower().endswith(".md"):
            if norm in paths:
                linked.add(norm)
            else:
                broken.append(target)
    for target in wiki:
        target = target.strip().removesuffix(".md")
        matches = [p for p in docs if p.removesuffix(".md").endswith("/" + target) or p.removesuffix(".md") == target]
        if len(matches) == 1:
            linked.add(matches[0])
        elif not matches:
            broken.append(target)
        else:
            broken.append(target + " (ambiguous)")
    linked.discard(index)
    if broken:
        return Finding("obsidian", "FAIL", "Unresolved Markdown/wiki links in index: " + ", ".join(broken[:12]), (index,))
    candidates = sorted(p for p in linked if p in docs)
    if not candidates:
        return Finding("obsidian", "FAIL", "Index has no valid links to additional docs/ notes", (index,))
    if not any(len(snapshot.read(p).split()) >= 25 for p in candidates[:3]):
        return Finding("obsidian", "FAIL", "Linked notes sampled are placeholders", (index, *candidates[:3]))
    return Finding("obsidian", "PASS", f"{len(docs)} Markdown notes, index with resolved links and substantive sample; not a complete content audit",
                   (index, *candidates[:3]))


def website(snapshot: Snapshot) -> Finding:
    if skipped := github_scope(snapshot, "website"):
        return skipped
    paths = snapshot.paths()
    invalid: list[str] = []
    for path in workflows(paths):
        content = snapshot.read(path)
        if not re.search(r"pyrlyn/ci/\.github/workflows/website\.ya?ml@|actions/(?:deploy-pages|upload-pages-artifact)@", content):
            continue
        try:
            doc = mapping(load_yaml(content))
            job_map = jobs(content)
            trigger = doc["on"]
            triggers = ({trigger} if isinstance(trigger, str) else set(trigger) if isinstance(trigger, (dict, list)) else set())
            if not {"push", "workflow_dispatch"} & triggers:
                invalid.append(f"{path}: no push or manual trigger")
                continue
            reusable = False
            upload = False
            deploy = False
            for job in job_map.values():
                data = mapping(job)
                uses = data.get("uses")
                if isinstance(uses, str) and re.fullmatch(r"pyrlyn/ci/\.github/workflows/website\.ya?ml@[^\s]+", uses):
                    reusable = True
                for step in sequence(data.get("steps", [])):
                    action = mapping(step).get("uses")
                    if isinstance(action, str):
                        upload |= action.startswith("actions/upload-pages-artifact@")
                        deploy |= action.startswith("actions/deploy-pages@")
            if reusable:
                if not {"website/site.json", "website/build.mjs"} <= paths:
                    invalid.append(f"{path}: missing generator config or build shim")
                    continue
                cfg = mapping(json.loads(snapshot.read("website/site.json")))
                if cfg.get("generator") != "pyrlyn/site-generator" or not re.fullmatch(r"v?\d+\.\d+\.\d+(?:[-+][\w.-]+)?", str(cfg.get("version", ""))):
                    invalid.append(f"{path}: unrecognized generator or unpinned version")
                    continue
                return Finding("website", "PASS", "Configured reusable website workflow with pinned generator; deployment not run", (path, "website/site.json"))
            if upload and deploy:
                return Finding("website", "PASS", "Configured Pages upload and deploy workflow; deployment not run", (path,))
            invalid.append(f"{path}: no reusable call or complete Pages upload/deploy")
        except (ValueError, TypeError, KeyError) as exc:
            invalid.append(f"{path}: invalid workflow: {exc}")
    return Finding("website", "FAIL", "; ".join(invalid) or "No supported website publication workflow found")


def creation_cap(api: Api, path: str) -> tuple[str, bool | None]:
    """Read-only diagnostic. True means a possible zero cap, not proven membership enforcement."""
    try:
        value = mapping(api.get(path))
        enabled, maximum, drafts = value.get("enabled"), value.get("max_open_pull_requests"), value.get("include_drafts")
        if not isinstance(enabled, bool) or type(maximum) is not int or not isinstance(drafts, bool) or maximum < 0:
            raise ValueError("Invalid creation-cap metadata")
        detail = f"enabled={str(enabled).lower()}, max_open={maximum}, include_drafts={str(drafts).lower()}"
        return detail, bool(enabled and maximum == 0 and drafts)
    except (AccessError, KeyError, ValueError, TypeError, OSError):
        return "unavailable (admin-level API access may be required)", None


def creation_policy(api: Api, repo: Repo) -> str | None:
    """The permanent "who can open pull requests" setting; None if GitHub does not report a known value."""
    try:
        value = mapping(api.get(f"repos/{repo.full_name}")).get("pull_request_creation_policy")
    except (AccessError, ValueError, OSError):
        return None
    return value if isinstance(value, str) and value in CREATION_POLICIES else None


def no_temporary_limit(api: Api, repo: Repo, org: str, provenance: str, reason: str,
                       org_cap: tuple[str, bool | None] | None, policy: str | None) -> Finding:
    org_path = f"orgs/{org}/interaction-limits/pulls/creation-cap"
    repo_path = f"repos/{repo.full_name}/interaction-limits/pulls/creation-cap"
    org_detail, org_zero = org_cap if org_cap is not None else creation_cap(api, org_path)
    repo_detail, repo_zero = creation_cap(api, repo_path)
    detail = (f"{reason}; repository PR creation policy: {policy or 'unavailable'}; "
              f"organization PR creation cap: {org_detail}; repository PR creation cap: {repo_detail}")
    evidence = (f"repos/{repo.full_name}", provenance, org_path, repo_path)
    if policy is None:
        return Finding("external_pr", "UNKNOWN", detail + "; policy evidence missing", evidence)
    if org_zero is None or repo_zero is None:
        return Finding("external_pr", "UNKNOWN", detail + "; cap evidence incomplete", evidence)
    if org_zero or repo_zero:
        return Finding("external_pr", "UNKNOWN", detail + "; zero cap does not establish member-only access or bypass behavior", evidence)
    return Finding("external_pr", "FAIL", detail + "; no membership-only PR restriction", evidence)


def external_pr(api: Api, repo: Repo, org: str, org_limit: object, org_error: str | None,
                now: datetime | None = None, org_cap: tuple[str, bool | None] | None = None) -> Finding:
    # A private repository with no outside collaborators is restricted to authorized members.
    # A public repo is not restricted by CODEOWNERS, a CLA, merge rules or ordinary PR rate limits.
    if repo.visibility == "internal":
        return Finding("external_pr", "UNKNOWN", "Internal repositories can be enterprise-visible; membership-only PR opening not provable")
    effective: dict[str, object] = {}
    provenance = ""
    policy = creation_policy(api, repo) if repo.visibility == "public" else None
    if policy == "collaborators_only":
        provenance = f"repos/{repo.full_name}"
    elif repo.visibility == "public":
        if org_error:
            return Finding("external_pr", "UNKNOWN", f"Organization interaction restrictions unavailable: {org_error}")
        effective = mapping(org_limit)
        provenance = f"orgs/{org}/interaction-limits"
        if not effective:
            provenance = f"repos/{repo.full_name}/interaction-limits"
            effective = mapping(api.get(provenance))
        if effective.get("limit") != "collaborators_only":
            return no_temporary_limit(api, repo, org, provenance, "Public repository does not restrict opening PRs to collaborators", org_cap, policy)
        expires = effective.get("expires_at")
        if not isinstance(expires, str):
            return Finding("external_pr", "UNKNOWN", "Interaction restriction has no verifiable expiration", (provenance,))
        try:
            expiry = datetime.fromisoformat(expires.replace("Z", "+00:00"))
            if expiry <= (now or datetime.now(timezone.utc)):
                return no_temporary_limit(api, repo, org, provenance, "Collaborators-only interaction restriction expired", org_cap, policy)
        except (ValueError, TypeError):
            return Finding("external_pr", "UNKNOWN", "Invalid expiration on interaction restriction", (provenance,))
    elif repo.visibility != "private":
        return Finding("external_pr", "UNKNOWN", "Unknown repository visibility")
    endpoint = f"repos/{repo.full_name}/collaborators?affiliation=outside"
    outside = pages(api, endpoint)
    if outside:
        return Finding("external_pr", "FAIL", f"{len(outside)} outside collaborator(s) have access; membership-only PR restriction not met", (endpoint,))
    if policy == "collaborators_only":
        return Finding("external_pr", "PASS", "Repository setting lets only collaborators open pull requests; no outside collaborators", (provenance, endpoint))
    if repo.visibility == "public":
        return Finding("external_pr", "PASS", f"Temporary collaborators-only interaction restriction active through {effective['expires_at']}; no outside collaborators; not a permanent policy", (provenance, endpoint))
    return Finding("external_pr", "PASS", "Private repository; no outside collaborators reported by GitHub", (endpoint,))


def guarded(name: str, fn: Callable[[], Finding]) -> Finding:
    try:
        return fn()
    except (AccessError, KeyError, ValueError, TypeError, OSError) as exc:
        return Finding(name, "UNKNOWN", str(exc))


def audit(api: Api, repo: Repo, org: str, org_limit: object, org_error: str | None,
          org_cap: tuple[str, bool | None] | None = None) -> Report:
    sha: str | None = None
    findings: list[Finding] = []
    try:
        snap = GitHubSnapshot.open(api, repo)
        sha = snap.sha
        for name, check in (("cue", cue), ("obsidian", obsidian), ("website", website)):
            findings.append(guarded(name, lambda: check(snap)))
    except (AccessError, ValueError, KeyError, TypeError) as exc:
        findings.extend(Finding(name, "UNKNOWN", f"Snapshot unavailable: {exc}") for name in CHECKS[:3])
    findings.append(guarded("external_pr", lambda: external_pr(api, repo, org, org_limit, org_error, org_cap=org_cap)))
    return Report(repo.full_name, repo.default_branch, sha, repo.archived, tuple(findings), repo.visibility)
