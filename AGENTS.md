# Agent instructions

Use the versions in mise.toml. Run `mise run setup`, `mise run test`, `mise run typecheck` and `mise run ci:check` before changing a branch. Do not edit generated workflows directly; use `mise run ci:gen`. Keep all production functions typed and strict mypy passing.

The checker operates read-only on audited repositories. Never apply suggested fixes automatically or silently add exclusions. Do not execute untrusted project code to verify CUE parity, publish websites, modify org settings or expose credentials. Maintain README and docs with changes, and use fixture-driven regression tests.
