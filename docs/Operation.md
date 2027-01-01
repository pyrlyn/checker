---
title: Operation
tags:
  - checker
---
# Operation and credentials

Run `mise install`, `mise run setup`, then `mise exec -- python -m pyrlyn_checker --gh --output audit.json` on a trusted logged-in developer machine. No repository contents are executed by the audit. A daily GitHub Actions schedule (05:15 UTC) and manual dispatch use the same CLI with a dedicated secret.

A separate `Checks` workflow verifies the generated workflows, types and tests on pull requests and on pushes to `main`. It uses no secret and does not audit anything. The audit credential must never be added to it: a pull request can change the code that it runs.

Use a dedicated narrowly scoped read credential covering all public organization repositories. Non-public repositories are excluded automatically before further API reads. Repository contents, metadata, administration/interaction restrictions and organization membership/administration endpoints must be readable. If permissions cannot be established, the relevant status remains UNKNOWN. Confirm public repository access and required policy endpoints with the administrator.

A report groups FAIL/UNKNOWN findings by repository and shows concrete remediation suggestions for review. It never changes settings or performs fixes. Public exclusions are edited manually in the configuration. Non-public exclusions are counted separately without names. Rate exhaustion stops additional API reads after a definitive limit response. Exit 2 takes precedence over exit 1 if both failures and unknowns exist. SKIP is not counted as a problem. The creation-cap GET endpoint may require an admin-level credential; keep CI permissions narrow and accept UNKNOWN if unavailable.

The full JSON report includes default ref, resolved SHA, archived flag, every check, evidence, and remediation. Non-public repository identifiers are omitted even from the default report. Both public Actions events use `--public-report`, which withholds names, refs, SHAs, evidence and individual findings of all non-public repositories, and suppresses sensitive initialization error details; only aggregate counts are shown. Exclusion names are redacted from the report (but YAML configuration committed to this public repository is itself public). The workflow never uploads the full report. Local reports are not redacted by default.

Return to [Home](Home.md).
