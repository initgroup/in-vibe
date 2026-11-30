"""Exercise loop decisions without invoking an AI provider, PostgreSQL, or nested tests."""

import argparse
import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from harness import controller


def checks(result="passed"):
    return {"project_policy": "passed", "ruff": "passed", "unit_http_arch": result, "postgres": "not_run"}


class ControllerTests(unittest.TestCase):
    def run_case(self, sequence, *, codex=False, review=False, decision=None, attempts=1, contract=None, repair_code=0):
        args = argparse.Namespace(seconds=30, attempts=attempts, codex=codex, review=review, db=False)
        with TemporaryDirectory() as temp, patch.object(controller, "SOURCE", Path(temp)), (
            patch.object(controller, "verify", side_effect=[
                (*item, []) if isinstance(item, tuple) else item for item in sequence
            ])
        ), patch.object(controller, "request_repair", return_value=repair_code) as repair, (
            patch.object(controller, "protected_files", side_effect=contract or [{}, {}, {}, {}])
        ), patch.object(controller, "request_review", return_value=decision) as reviewer, (
            patch.object(controller.shutil, "which", return_value="codex")
        ), patch.object(controller, "changed_source_files", return_value=["src/domain.py"]), redirect_stdout(StringIO()):
            code = controller.operate(args)
            self.assertEqual(reviewer.call_count, int(review and sequence[-1][0] == 0))
            files = list((Path(temp) / ".harness/controller").glob("*.json"))
            self.assertEqual(len(files), 1)
            return code, json.loads(files[0].read_text(encoding="utf-8")), repair.call_count

    def test_default_failure_hands_off_without_ai(self):
        code, state, calls = self.run_case([(1, checks("failed"))])
        self.assertEqual((code, state["state"], calls), (1, "human_review", 0))

    def test_budgeted_repair_and_same_gate(self):
        code, state, calls = self.run_case([(1, checks("failed")), (0, checks())], codex=True)
        self.assertEqual((code, state["state"], calls), (0, "verified", 1))
        self.assertEqual([row["unit_http_arch"] for row in state["checks"]], ["failed", "passed"])

    def test_persistent_failure_stops_at_budget(self):
        code, state, calls = self.run_case([(1, checks("failed"))] * 2, codex=True)
        self.assertEqual((code, state["state"], calls), (1, "human_review", 1))

    def test_missing_prerequisite_is_not_an_app_repair(self):
        code, state, calls = self.run_case([(2, checks("blocked"))], codex=True)
        self.assertEqual((code, state["state"], calls), (2, "setup_required", 0))

    def test_protected_change_hands_off_before_next_check(self):
        code, state, calls = self.run_case([(1, checks("failed"))], codex=True,
                                          contract=[{"rules": "v1"}, {"rules": "v1"}, {"rules": "v2"}])
        self.assertEqual((code, state["state"], calls), (1, "human_review_contract_changed", 1))

    def test_deadline_releases_control(self):
        code, state, calls = self.run_case([TimeoutError()], codex=True)
        self.assertEqual((code, state["state"], calls), (1, "human_review_interrupted", 0))

    def test_independent_reviewer_can_hold_a_passing_gate(self):
        decision = {"decision": "human_review", "findings": ["missing_acceptance"]}
        code, state, calls = self.run_case([(0, checks())], review=True, decision=decision)
        self.assertEqual((code, state["state"], calls, state["review"]), (1, "human_review", 0, decision))

    def test_approval_is_evidence_after_tests_not_a_deployment(self):
        decision = {"decision": "approved", "findings": []}
        code, state, calls = self.run_case([(0, checks())], review=True, decision=decision)
        self.assertEqual((code, state["state"], calls, state["review"]), (0, "verified", 0, decision))
        self.assertEqual(state["changed_source_files"], ["src/domain.py"])

    def test_review_checks_structured_response_and_never_writes_source(self):
        result = {"decision": "approved", "findings": []}

        def cli(argv, deadline, *, prompt, env):
            self.assertEqual(argv[:4], ["codex", "exec", "--sandbox", "read-only"])
            self.assertNotIn("PGPASSWORD", env)
            self.assertNotIn("TEST_PGPASSWORD", env)
            Path(argv[argv.index("-o") + 1]).write_text(json.dumps(result), encoding="utf-8")
            return 0, ""

        with patch.object(controller, "invoke", side_effect=cli):
            self.assertEqual(controller.request_review("codex", 30), result)
            for invalid in ({"findings": ["changed_contract"]}, {"extra": "raw output"}, {"decision": "unknown"}):
                with self.subTest(invalid=invalid):
                    result = {"decision": "approved", "findings": [], **invalid}
                    with self.assertRaises(ValueError):
                        controller.request_review("codex", 30)

    def test_omitted_db_cannot_claim_full_verification(self):
        report = {
            "schema_version": 1,
            "status": "passed",
            "exit_code": 0,
            "checks": [{"name": k, "status": v} for k, v in checks().items()],
        }
        with patch.object(controller, "invoke", return_value=(0, json.dumps(report))):
            with self.assertRaises(ValueError):
                controller.verify(True, 10)
