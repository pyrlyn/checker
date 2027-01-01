<h1><picture><source media="(prefers-color-scheme: dark)" srcset="assets/logo-dark.svg"><img src="assets/logo.svg" width="32" height="32" align="absmiddle" alt=""></picture> Pyrlyn Checker</h1>

Read-only Python CLI for auditing public repositories in a configured GitHub organization. It never changes repository settings, code, workflows, access, or exclusions.

## Run

Tools are pinned via [mise](https://mise.jdx.dev/): Python 3.15.3 (stable) and CUE 0.18.1.

```sh
mise install
mise run setup
mise run test
mise run typecheck
mise exec -- python -m pyrlyn_checker --gh --output audit.json
```

The local `--gh` option uses the authenticated GitHub CLI credential without printing it. For automation, provide the separate environment variable `CHECKER_GITHUB_TOKEN` (or `GH_TOKEN` for a local run). Do not put a token in source, YAML, command arguments, reports or logs. A token covering the whole organization is necessary for complete discovery.

The default console report lists only repositories with problems, with rule, reason, evidence and suggested remediation. Use `--format markdown` for Markdown or `--format json` for machine-readable stdout; `--output audit.json` writes the complete report independently. Repositories are sorted, archived repositories are included, and failures remain distinguishable from unknown evidence.

Exit code: **0** all applicable checks pass (SKIP is not a failure), **1** at least one failure with no unknowns, **2** invalid config, incomplete discovery, unavailable evidence or any unknown check (other failures are still reported).

## Configuration

Edit [repositories.yaml](repositories.yaml):

```yaml
organization: pyrlyn
visibility: public
exclude: []
```

Every public repository returned by the authenticated organization API is audited on each run; private/internal/unknown visibility is excluded before content or policy reads. The default branch is discovered from its metadata and the exact commit SHA is reported. Exclude entries are manual, e.g. `exclude: [example, pyrlyn/another-example]`. Unknown, non-public, duplicate or different-organization exclusions are configuration errors. Initially no public repositories are manually excluded. This repository is public; a manually added exclusion is itself public source, so do not put confidential names in the list without authorization. The checker never adds exclusions or discovers repositories outside the configured organization.

## Checks

CUE and website checks apply only when at least one tracked path exists under `.github/`; otherwise both are SKIP. Empty or inaccessible Git trees remain UNKNOWN. Obsidian applies only if at least one tracked `.md` file other than `README.md` (case-insensitive basename at any path) exists; otherwise it is SKIP. External PR policy applies regardless.

- **CUE** — source package in `ci/cue/`, pinned tool in `mise.toml`, generation/check tasks and parsed generated workflow. This is a structural check, not execution of untrusted repository scripts or generation-parity verification.
- **Obsidian** — documentation in `docs/`, usable index with resolvable Markdown/Obsidian wiki links and sampled substantive notes. This is not an editorial audit of every page.
- **Website** — parsed GitHub Actions workflow with push/manual trigger and Pyrlyn reusable website workflow with pinned generator and build shim, or Pages artifact-upload/deploy actions. Does not deploy or prove a successful deployment.
- **External PRs** — the repository setting for who can open pull requests (`pull_request_creation_policy`), GitHub interaction restrictions and outside collaborator access. A repository set to `collaborators_only` without outside collaborators passes; a missing setting is UNKNOWN. A public repo that lets everyone open pull requests, lacking active collaborators-only restrictions and with disabled or positive creation caps fails. Organization and repository PR creation-cap GETs are diagnostic; a positive cap limits counts, not membership. An inaccessible cap or potential zero cap without independently verified restrictions remains UNKNOWN. GitHub currently documents Administration write permission even for these GETs; do not expand the CI credential. The checker performs GET requests only. Active temporary restriction without outside collaborators passes current-state only. Non-public repositories are outside the audit scope. Rules targeting merges, CODEOWNERS, a README/CLA or ordinary PR caps do not restrict who can open a pull request. GitHub's interaction limits expire; they are not taken as proof of a permanent restriction.

HTTP/authentication/rate-limit failures, missing evidence and truncated snapshots are treated as unknown rather than a false pass. An authenticated token can only enumerate repositories it can see; verify it covers all public organization repositories. `--public-only` is an explicit incomplete mode and always exits 2.

## Daily and manual workflow

The generated GitHub Actions workflow runs daily at 05:15 UTC and supports **Run workflow** at any time. It uses identical audit/report logic for both events and writes the readable list to the job summary. It uses Ubuntu Linux only. Because this repository is public, both events use `--public-report` to redact all non-public repository identifiers, refs, SHAs, evidence, findings and exclusion names; only aggregate counts of non-public exclusions appear. No unredacted report or JSON artifact is published. Run locally with the default private report to see all findings. A separate repository or organization Actions secret named `CHECKER_GITHUB_TOKEN` is required; the default repository GITHUB_TOKEN is not enough for cross-repository policy metadata. Provision a fine-grained read-only token or GitHub App credential with access to all public organization repositories: Contents read, Metadata read, repository Administration read for interaction restrictions/outside collaborators, and requisite organization Administration/Members read for organization interaction limits. Confirm the credential can read those endpoints; never grant write permissions merely to audit. No existing secret is reused. A credential that cannot access needed organization/repository data produces UNKNOWN and nonzero exit.

## Checks on pull requests

The `Checks` workflow runs `ci:check`, `typecheck` and `test` on every pull request and on pushes to `main`. It has read-only access to this repository and never receives `CHECKER_GITHUB_TOKEN`, so it does not run the audit itself.

Workflow sources are [ci/cue/ci.cue](ci/cue/ci.cue) (audit) and [ci/cue/checks.cue](ci/cue/checks.cue) (checks), with shared steps in [ci/cue/steps.cue](ci/cue/steps.cue). Run `mise run ci:gen` to regenerate and `mise run ci:check` to verify exact parity. Do not edit generated YAML by hand. The checker never publishes websites or changes audited repositories.

See [documentation](docs/Home.md) for checks and operation details.
