from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from .checks import audit, creation_cap
from .github import AccessError, Github, discover
from .model import Config, ConfigError, Finding, Repo, Report, mapping


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Read-only audit of public repositories in a configured GitHub organization")
    p.add_argument("--config", type=Path, default=Path("repositories.yaml"))
    p.add_argument("--format", choices=("text", "json", "markdown"), default="text", help="Report format")
    p.add_argument("--json", action="store_true", help="Alias for --format json")
    p.add_argument("--output", type=Path, help="Write the same machine-readable report here")
    p.add_argument("--workers", type=int, default=4, choices=range(1, 9), metavar="1..8")
    p.add_argument("--gh", action="store_true", help="Use token from authenticated local gh CLI (never printed)")
    p.add_argument("--public-report", action="store_true", help="Redact non-public repository names, refs, SHAs, evidence and errors (for public CI)")
    p.add_argument("--public-only", action="store_true", help="Explicitly allow incomplete public-only discovery (exit 2)")
    return p


def github_token(use_gh: bool) -> str | None:
    if token := (os.getenv("CHECKER_GITHUB_TOKEN") or os.getenv("GH_TOKEN")):
        return token
    if use_gh:
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=15, check=False)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
        raise AccessError("Local gh authenticated token unavailable")
    return None


def exit_code(reports: list[Report], incomplete: bool) -> int:
    if incomplete or any(f.status == "UNKNOWN" for r in reports for f in r.findings):
        return 2
    return int(any(f.status == "FAIL" for r in reports for f in r.findings))


REMEDIATION = {
    "cue": "Add/fix ci/cue sources, pin CUE in mise and regenerate/check workflows.",
    "obsidian": "Create a useful docs/ vault index and fix links to substantive notes.",
    "website": "Configure a reusable Pyrlyn website workflow or complete Pages upload/deploy pipeline.",
    "external_pr": "Let only collaborators open pull requests in the repository settings and review outside collaborator access; no automatic changes.",
}


def advice(finding: Finding) -> str:
    if finding.status == "UNKNOWN":
        return "Resolve read permissions/API or missing evidence and rerun; no compliance conclusion."
    return REMEDIATION[finding.check]


def select_repositories(config: Config, repos: list[Repo]) -> tuple[list[Repo], list[str], int]:
    """Audit public repositories only. Never return non-public identifiers as exclusions."""
    public = [r for r in repos if r.visibility == config.visibility]
    exclude = set(config.exclude)
    known = {r.full_name.partition("/")[2].casefold() for r in public}
    if unknown_excludes := sorted(exclude - known):
        raise ConfigError(f"Unknown excluded public repositories: {', '.join(unknown_excludes)}")
    manual = [r.full_name for r in public if r.full_name.partition("/")[2].casefold() in exclude]
    selected = [r for r in public if r.full_name not in manual]
    return selected, manual, len(repos) - len(public)


def render_report(org: str, reports: list[Report], discovered: int, excluded: list[str], incomplete: bool, markdown: bool,
                  public_report: bool = False, non_public_excluded: int = 0) -> str:
    heading = "# " if markdown else ""
    problem = [r for r in reports if any(f.status in ("FAIL", "UNKNOWN") for f in r.findings)]
    counts = {s: sum(f.status == s for r in reports for f in r.findings) for s in ("PASS", "FAIL", "UNKNOWN", "SKIP")}
    failed_repos = sum(any(f.status == "FAIL" for f in r.findings) for r in reports)
    unknown_repos = sum(any(f.status == "UNKNOWN" for f in r.findings) for r in reports)
    lines = [f"{heading}{org} — Repository standards audit",
             f"Repos: {discovered} discovered · {len(reports)} audited · {len(excluded)+non_public_excluded} excluded",
             f"Exclusions: {non_public_excluded} non-public (visibility policy) · {len(excluded)} manual public",
             f"Repositories: {len(reports)-len(problem)} passing applicable checks · {failed_repos} with failures · {unknown_repos} with unknowns (may overlap)",
             f"Checks: {counts['PASS']} PASS · {counts['FAIL']} FAIL · {counts['UNKNOWN']} UNKNOWN · {counts['SKIP']} SKIP"]
    if excluded and not public_report:
        lines.append("Excluded: " + ", ".join(excluded))
    if public_report:
        hidden = [r for r in reports if r.visibility != "public"]
        lines.append(f"Non-public repository details redacted: {len(hidden)} audited; aggregate checks: "
                     + ", ".join(f"{status} {sum(f.status == status for r in hidden for f in r.findings)}"
                                 for status in ("PASS", "FAIL", "UNKNOWN", "SKIP")))
        problem = [r for r in problem if r.visibility == "public"]
    if incomplete:
        lines.append("WARNING: public-only discovery is incomplete.")
    if not problem:
        lines.append("\nAll reported applicable checks pass." if public_report else "\nAll audited applicable checks pass.")
    for report in problem:
        lines.extend(["", f"{'## ' if markdown else ''}{report.repository} ({report.ref}{', archived' if report.archived else ''})"])
        for f in report.findings:
            if f.status in ("PASS", "SKIP"):
                continue
            # Repository content is untrusted. Keep report lines bounded and prevent raw HTML in Actions Markdown.
            import html
            def fmt(v: str) -> str:
                flat = v.replace("\n", " ").replace("\r", " ")
                return html.escape(flat) if markdown else flat
            lines.append(f"- {f.status} · {f.check}: {fmt(f.message)}")
            if f.evidence:
                lines.append("  Evidence: " + ", ".join(fmt(e) for e in f.evidence))
            lines.append("  Suggested action: " + advice(f))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        config = Config.read(args.config)
        token = github_token(args.gh)
        if not token and not args.public_only:
            raise AccessError("An organization-wide read token is required; use --gh or CHECKER_GITHUB_TOKEN")
        api = Github(token)
        repos = discover(api, config.organization)
        selected, excluded, non_public_excluded = select_repositories(config, repos)
        org_limit: object = {}
        org_error: str | None = None
        try:
            org_limit = mapping(api.get(f"orgs/{config.organization}/interaction-limits"))
        except (AccessError, KeyError, ValueError, TypeError) as exc:
            org_error = str(exc)
        org_cap = creation_cap(api, f"orgs/{config.organization}/interaction-limits/pulls/creation-cap")
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            reports = list(pool.map(lambda r: audit(api, r, config.organization, org_limit, org_error, org_cap), selected))
        counts = {s: sum(f.status == s for r in reports for f in r.findings) for s in ("PASS", "FAIL", "UNKNOWN", "SKIP")}
        incomplete = not bool(token)
        code = exit_code(reports, incomplete)
        private = [r for r in reports if r.visibility != "public"]
        visible = [r for r in reports if not args.public_report or r.visibility == "public"]
        data = {"organization": config.organization, "discovered": len(repos),
                "excluded": len(excluded)+non_public_excluded,
                "manual_public_exclusions": len(excluded) if args.public_report else excluded,
                "non_public_excluded": non_public_excluded,
                "public_only_incomplete": incomplete, "audited": len(reports), "checks": counts, "exit_code": code,
                "repositories": [{**asdict(r), "findings": [{**asdict(f), "remediation": advice(f) if f.status in ("FAIL", "UNKNOWN") else None} for f in r.findings]} for r in visible]}
        if args.public_report:
            data["redacted_non_public"] = {
                "repositories": len(private),
                "checks": {status: sum(f.status == status for r in private for f in r.findings)
                           for status in ("PASS", "FAIL", "UNKNOWN", "SKIP")},
            }
        rendered = json.dumps(data, indent=2, ensure_ascii=False)
        if args.output:
            args.output.write_text(rendered + "\n", encoding="utf-8")
        if args.json or args.format == "json":
            print(rendered)
        else:
            print(render_report(config.organization, reports, len(repos),
                                excluded, incomplete, args.format == "markdown", args.public_report, non_public_excluded))
        return code
    except (AccessError, ConfigError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        message = ("checker: audit initialization or discovery failed; inspect a private local run for details"
                   if args.public_report else f"checker: {exc}")
        print(message, file=sys.stderr)
        failure = {"exit_code": 2, "error": message, "repositories": []}
        if args.output:
            args.output.write_text(json.dumps(failure, indent=2) + "\n", encoding="utf-8")
        if args.json or args.format == "json":
            print(json.dumps(failure))
        else:
            import html
            print(html.escape(message) if args.format == "markdown" else message)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
