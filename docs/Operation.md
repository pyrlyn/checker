---
title: Operation
tags:
  - checker
---
# Operation and credentials

Run `mise install`, `mise run setup`, then `mise exec -- python -m pyrlyn_checker --gh --output audit.json` on a trusted logged-in developer machine. No repository contents are executed by the audit. A daily GitHub Actions schedule (05:15 UTC) and manual dispatch use the same CLI with a dedicated secret.

Use a dedicated narrowly scoped read credential covering all organization repositories, including private repositories. Repository contents, metadata, administration/interaction restrictions and organization membership/administration endpoints must be readable. If permissions cannot be established, the relevant status remains UNKNOWN. A token may see only a subset of private repositories; confirm all-repository access with the administrator.

A report groups FAIL/UNKNOWN findings by repository and shows concrete remediation suggestions for review. It never changes settings or performs fixes. Exclusions are edited manually in the configuration. Rate exhaustion stops additional API reads after a definitive limit response. Exit 2 takes precedence over exit 1 if both failures and unknowns exist.

The full JSON report includes default ref, resolved SHA, archived flag, every check, evidence, and remediation. Do not make reports from private repositories public without reviewing their contents. Both public Actions events use `--public-report`, which withholds names, refs, SHAs, evidence and individual findings of all non-public repositories, and suppresses sensitive initialization error details; only aggregate counts are shown. Exclusion names are redacted from the report (but YAML configuration committed to this public repository is itself public). The workflow never uploads the full report. Local reports are not redacted by default.

Return to [Home](Home.md).
