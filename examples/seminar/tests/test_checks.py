import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from harness import validate as check
from harness.check_db import TestDatabaseUnavailable, require_test_database
from harness.run_suite import module_names, suite_summary, verdict
from harness.verify_drill import run_drill

TARGET = {
    "TEST_PGHOST": "127.0.0.1",
    "TEST_PGPORT": "55432",
    "TEST_PGDATABASE": "seminar_test",
    "TEST_PGUSER": "seminar_test",
    "TEST_PGPASSWORD": "fixture-placeholder",
}


class DatabaseGuardTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.env_path = Path(folder.name) / ".env"

    def test_existing_development_configuration_is_never_a_fallback(self):
        dev = {key.removeprefix("TEST_"): value for key, value in TARGET.items()}
        with self.assertRaisesRegex(TestDatabaseUnavailable, "explicit_test_db_settings_required"):
            require_test_database(dev, self.env_path)

    def test_loopback_named_test_identity_is_accepted(self):
        valid = require_test_database(TARGET, self.env_path)
        self.assertEqual((valid["host"], valid["port"], valid["database"], valid["user"]),
                         ("127.0.0.1", 55432, "seminar_test", "seminar_test"))

    def test_routing_overrides_remote_or_wrong_identity_are_refused(self):
        for override in (
            {"PGHOSTADDR": "192.0.2.1"}, {"PGSERVICE": "other"}, {"PGOPTIONS": "-c x=y"},
            {"TEST_PGHOST": "192.0.2.1"}, {"TEST_PGUSER": "src"}, {"TEST_PGDATABASE": "application"},
            {"TEST_PGPORT": "0"}, {"TEST_PGPORT": "invalid"}, {"TEST_PGPASSWORD": ""},
        ):
            with self.subTest(override=list(override)):
                with self.assertRaises(TestDatabaseUnavailable):
                    require_test_database({**TARGET, **override}, self.env_path)


class QualityGateTests(unittest.TestCase):
    def test_gate_discovers_new_feature_and_db_suites_and_keeps_mandatory_modules(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            (directory / "test_course_export.py").touch()
            (directory / "test_postgres_export.py").touch()
            core = module_names("core", directory)
            db = module_names("postgres", directory)
        self.assertIn("tests.test_course_export", core)
        self.assertNotIn("tests.test_postgres_export", core)
        self.assertIn("tests.test_domain", core)
        self.assertEqual(db, ["tests.test_postgres", "tests.test_postgres_export"])
    def test_not_requesting_db_does_not_load_files_or_connect(self):
        with patch.object(check, "require_test_database") as preflight:
            self.assertEqual(check.postgres_check(False)["status"], "not_run")
            preflight.assert_not_called()

    def test_invalid_db_is_blocked_and_does_not_attempt_connection(self):
        with patch.object(check, "require_test_database",
                          side_effect=TestDatabaseUnavailable("explicit_test_db_settings_required")):
            with patch.object(check, "database_ready") as connect:
                self.assertEqual(check.postgres_check(True)["status"], "blocked")
                connect.assert_not_called()

    def test_child_timeout_produces_no_raw_command_or_logs(self):
        marker = "private-sample-value"
        error = subprocess.TimeoutExpired(["command", marker], 1, output=marker)
        with patch.object(subprocess, "run", side_effect=error):
            result = check.run_command("unit_http_arch", ["command"], 1)
        self.assertEqual((result["status"], result["reason"]), ("failed", "timeout"))
        self.assertNotIn(marker, json.dumps(result))

    def test_omitted_required_tests_cannot_yield_success(self):
        item = Mock(testsRun=0, skipped=[], expectedFailures=[])
        item.wasSuccessful.return_value = True
        self.assertEqual(verdict(item), 2)
        item.testsRun = 1
        item.skipped = [("case", "reason")]
        self.assertEqual(verdict(item), 2)
        item.skipped = []
        self.assertEqual(verdict(item), 0)

    def test_diagnostic_names_retain_failures_and_skips_without_exception_values(self):
        marker = "never-echo-this-sample"
        failed = unittest.FunctionTestCase(lambda: None)
        skipped = unittest.FunctionTestCase(lambda: None)
        failed.id = lambda: "tests.test_web.WebTest.test_accept"
        skipped.id = lambda: "tests.test_web.WebTest.test_staff"
        result = unittest.TestResult()
        result.testsRun = 2
        result.failures.append((failed, f"Authorization: {marker}"))
        result.skipped.append((skipped, marker))
        details = check.safe_suite_fields(suite_summary(result))
        self.assertEqual(details["failed_tests"], [failed.id()])
        self.assertEqual(details["skipped_tests"], [skipped.id()])
        self.assertEqual((details["failed_count"], details["skipped_count"]), (1, 1))
        self.assertNotIn(marker, json.dumps(details))
        with self.assertRaises(ValueError):
            check.safe_suite_fields({**details, "failed_tests": [f"bad test ({marker})"]})

    def test_lint_retains_rule_and_source_position_without_raw_output(self):
        item = {"filename": str(check.ROOT / "src/main.py"), "code": "F821",
                "location": {"row": 23}, "message": "example-sensitive-text"}
        self.assertEqual(check.safe_lint_fields([item]), {
            "findings": [{"rule": "F821", "file": "src/main.py", "line": 23}],
        })

    def test_deliberate_failure_and_fix_run_the_same_acceptance_fixture(self):
        self.assertEqual(run_drill(), [1, 0])
