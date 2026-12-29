---
title: Rules
tags:
  - checker
---
# Rules and evidence

An audit uses a commit-resolved Git tree rather than a moving default branch. Symlinks are not treated as supported files. A truncated tree yields UNKNOWN. Blob reads are bounded to 1 MiB text per file and cached for the current repository.

The CUE check verifies presence of a workflow source package, generation entrypoint, mise tool/task pins, and parseable generated workflow. It intentionally never executes downloaded project code and therefore cannot prove those workflows are identical to a fresh export. The website check is similarly static. The documentation check validates links in a vault index and samples linked notes; it does not assert that every note is correct.

The pull request policy check reads organization/repository interaction limits and outside collaborators. A temporary public collaborators-only limit must still be active and have no outside collaborators to pass current-state. Ordinary merge protections and contribution rules are separate. Review the official [GitHub interaction API](https://docs.github.com/en/rest/interactions/repos) and [organization interaction API](https://docs.github.com/en/rest/interactions/orgs). An inaccessible endpoint is UNKNOWN. Private repositories are not assumed compliant without checking outside collaborator access; internal visibility cannot prove organization-only access.

Return to [Home](Home.md).
