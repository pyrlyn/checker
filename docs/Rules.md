---
title: Rules
tags:
  - checker
---
# Rules and evidence

An audit uses a commit-resolved Git tree rather than a moving default branch. CUE and website checks are SKIP if no tracked path exists under `.github/`; an empty or inaccessible tree is UNKNOWN. Obsidian is SKIP if all tracked Markdown files are README.md files (or there are none), case-insensitive at any path; other Markdown such as CHANGELOG.md or LICENSE.md qualifies. External PR checks always apply. Symlinks are not treated as supported files. A truncated tree yields UNKNOWN. Blob reads are bounded to 1 MiB text per file and cached for the current repository.

The CUE check verifies presence of a workflow source package, generation entrypoint, mise tool/task pins, and parseable generated workflow. It intentionally never executes downloaded project code and therefore cannot prove those workflows are identical to a fresh export. The website check is similarly static. The documentation check validates links in a vault index and samples linked notes; it does not assert that every note is correct.

The pull request policy check first reads `pull_request_creation_policy` from the repository data (`GET /repos/{owner}/{repo}`), the permanent setting for who can open pull requests:

- `collaborators_only`: PASS if the repository has no outside collaborators, FAIL if it has any. Interaction limits and creation caps are not read.
- `all`: anyone can open pull requests, so the result is FAIL unless an active temporary limit (below) restricts them.
- missing, unreadable or an unknown value: UNKNOWN unless an active temporary limit restricts them. It is never treated as `all` or as `collaborators_only`.

If the setting does not restrict pull requests, the check reads organization/repository interaction limits and outside collaborators. A temporary public collaborators-only limit must still be active and have no outside collaborators to pass current-state. Ordinary merge protections and contribution rules are separate. Organization and repository creation-cap settings are read via GET as diagnostic evidence only: disabled/positive caps do not prevent outsiders from opening PRs, and zero caps cannot prove membership-only access. Missing cap evidence is UNKNOWN without an independently verified temporary restriction. GitHub documents Administration write permission even for these GET endpoints; never automatically expand the CI token. Review the official [GitHub interaction API](https://docs.github.com/en/rest/interactions/repos) and [organization interaction API](https://docs.github.com/en/rest/interactions/orgs). The setting is described in [the GitHub changelog](https://github.blog/changelog/2026-02-04-new-repository-settings-for-configuring-pull-request-access/). An inaccessible endpoint is UNKNOWN. Private, internal and unknown-visibility repositories are excluded before audit; no compliance conclusions are reported for them.

Return to [Home](Home.md).
