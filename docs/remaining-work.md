---
title: Remaining work
tags:
  - checker
---
# Remaining work

State as of 2026-12-31: the checker is new and its own tests pass, but the scheduled audit fails every day because no credential is configured, so there is no complete report yet. There is no release; the package version is 0.1.0.

## P1: the audit does not run

- [ ] **Configure `CHECKER_GITHUB_TOKEN`.** The scheduled audit should produce a report. Done when the secret is set and a scheduled run prints the redacted report. Source: [#2](https://github.com/pyrlyn/checker/issues/2), [Operation and credentials](Operation.md).

## P2: planned scope

- [ ] **Read the pull request creation policy of a repository.** The external pull request check looks only at interaction limits and creation caps, so a repository that restricts creation to collaborators in its settings does not pass. Done when the check uses `pull_request_creation_policy`, tests cover both values, and [Rules and evidence](Rules.md) describes it. Source: [`checks.py`](../src/pyrlyn_checker/checks.py).
- [ ] **Align the CUE rule with the shared generator.** The rule requires mise tasks `ci:gen` and `ci:check`, while most repositories run `bash ci/cue/gen.sh` from [pyrlyn/ci](https://github.com/pyrlyn/ci) directly. Done when the rule accepts that entry point, or the organization rules ask for the tasks, and [Rules and evidence](Rules.md) says which. Source: [`checks.py`](../src/pyrlyn_checker/checks.py).
- [ ] **Check pull requests.** Tests, type check and generation check run only on schedule and by hand. Done when they also run on pull requests and pushes to `main`, without the audit credential. Source: [`audit.yml`](../.github/workflows/audit.yml).

## P3: polish

- [ ] **Use the shared CI module.** Done when the workflow is generated through pyrlyn/ci and its action pins carry the version comment. This is part of the organization-wide move to the shared CI. Source: [`ci/cue`](../ci/cue).

## In progress

- [#1](https://github.com/pyrlyn/checker/pull/1): Renovate configuration that extends the shared preset; ready to merge.

Return to [Home](Home.md).
