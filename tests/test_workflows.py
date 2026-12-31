from __future__ import annotations

import unittest
from pathlib import Path

from pyrlyn_checker.model import load_yaml, mapping, sequence

WORKFLOWS = Path(__file__).resolve().parent.parent / ".github" / "workflows"


class Tests(unittest.TestCase):
    def test_checks_run_on_pull_requests_and_main(self) -> None:
        workflow = mapping(load_yaml((WORKFLOWS / "checks.yml").read_text(encoding="utf-8")))
        triggers = mapping(workflow["on"])
        self.assertEqual(set(triggers), {"pull_request", "push"})
        self.assertEqual(mapping(triggers["push"])["branches"], ["main"])
        job = mapping(mapping(workflow["jobs"])["checks"])
        commands = {mapping(step).get("run") for step in sequence(job["steps"])}
        self.assertLessEqual({"mise run ci:check", "mise run typecheck", "mise run test"}, commands)

    def test_checks_receive_no_credential(self) -> None:
        text = (WORKFLOWS / "checks.yml").read_text(encoding="utf-8")
        self.assertNotIn("secrets", text)
        self.assertNotIn("CHECKER_GITHUB_TOKEN", text)
        self.assertEqual(mapping(load_yaml(text))["permissions"], {"contents": "read"})


if __name__ == "__main__":
    unittest.main()
