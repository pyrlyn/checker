# Pyrlyn Checker

Read-only Python CLI for auditing every repository in a configured GitHub organization. It never changes repository settings, code, workflows, access, or exclusions.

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

Exit code: **0** all audited checks pass, **1** at least one failure with no unknowns, **2** invalid config, incomplete discovery, unavailable evidence or any unknown check (other failures are still reported).

## Configuration

Edit [repositories.yaml](repositories.yaml):

```yaml
organization: pyrlyn
exclude: []
```

Every repository returned by the authenticated organization API is audited on each run; the default branch is discovered from its metadata and the exact commit SHA is reported. Exclude entries are manual, e.g. `exclude: [example, pyrlyn/another-example]`. Unknown, duplicate or different-organization exclusions are configuration errors. Initially no repositories are excluded. This repository is public; a manually added exclusion is itself public source, so do not put confidential names in the list without authorization. The checker never adds exclusions or discovers repositories outside the configured organization.

## Checks

- **CUE** — source package in `ci/cue/`, pinned tool in `mise.toml`, generation/check tasks and parsed generated workflow. This is a structural check, not execution of untrusted repository scripts or generation-parity verification.
- **Obsidian** — documentation in `docs/`, usable index with resolvable Markdown/Obsidian wiki links and sampled substantive notes. This is not an editorial audit of every page.
- **Website** — parsed GitHub Actions workflow with push/manual trigger and Pyrlyn reusable website workflow with pinned generator and build shim, or Pages artifact-upload/deploy actions. Does not deploy or prove a successful deployment.
- **External PRs** — actual GitHub interaction restrictions and outside collaborator access. A public repo lacking active collaborators-only restrictions fails. Active temporary restriction without outside collaborators passes current-state only. Private repo with zero outside collaborators passes; enterprise-visible internal repositories are unknown. Rules targeting merges, CODEOWNERS, a README/CLA or ordinary PR caps do not restrict who can open a pull request. GitHub's interaction limits expire; permanent member-only PR opening is not inferred.

HTTP/authentication/rate-limit failures, missing evidence and truncated snapshots are treated as unknown rather than a false pass. An authenticated token can only enumerate repositories it can see; verify it covers all organization repositories. `--public-only` is an explicit incomplete mode and always exits 2.

## Daily and manual workflow

The generated GitHub Actions workflow runs daily at 05:15 UTC and supports **Run workflow** at any time. It uses identical audit/report logic for both events and writes the readable list to the job summary. It uses Ubuntu Linux only. Because this repository is public, both events use `--public-report` to redact all non-public repository identifiers, refs, SHAs, evidence, findings and exclusion names; only aggregate counts of non-public results appear. No unredacted report or JSON artifact is published. Run locally with the default private report to see all findings. A separate repository or organization Actions secret named `CHECKER_GITHUB_TOKEN` is required; the default repository GITHUB_TOKEN is not enough for cross-repository private data. Provision a fine-grained read-only token or GitHub App credential with access to all organization repositories: Contents read, Metadata read, repository Administration read for interaction restrictions/outside collaborators, and requisite organization Administration/Members read for organization interaction limits. Confirm the credential can read those endpoints; never grant write permissions merely to audit. No existing secret is reused. A credential that cannot access needed organization/repository data produces UNKNOWN and nonzero exit.

Workflow source is [ci/cue/ci.cue](ci/cue/ci.cue). Run `mise run ci:gen` to regenerate and `mise run ci:check` to verify exact parity. Do not edit generated YAML by hand. The checker never publishes websites or changes audited repositories.

See [documentation](docs/Home.md) for checks and operation details.
