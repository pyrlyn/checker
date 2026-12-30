# Agent instructions

Before changes, read the current
[Pyrlyn organization policy](https://github.com/pyrlyn/.github/blob/main/docs/Home.md),
including the Markdown filename rule. Apply only
[engineering profiles](https://github.com/pyrlyn/.github/blob/main/docs/profiles/index.md)
relevant to this repository.

Follow more-specific project and nested agent instructions without silently waiving
mandatory organization safety or owner-approval rules. If applicable instructions conflict
or the canonical policy is unavailable for a policy-sensitive change, ask the maintainer.

Use the versions in mise.toml. Run `mise run setup`, `mise run test`, `mise run typecheck` and `mise run ci:check` before changing a branch. Do not edit generated workflows directly; use `mise run ci:gen`. Keep all production functions typed and strict mypy passing.

The checker operates read-only on audited repositories. Never apply suggested fixes automatically or silently add exclusions. Do not execute untrusted project code to verify CUE parity, publish websites, modify org settings or expose credentials. Maintain README and docs with changes, and use fixture-driven regression tests.
