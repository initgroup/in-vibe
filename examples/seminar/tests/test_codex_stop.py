import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from harness import codex_stop


def report(status="passed", checks=None):
    exit_code = codex_stop.EXIT_CODES[status]
    statuses = {"postgres": "not_run", **(checks or {})}
    return exit_code, {
        "schema_version": 1, "status": status, "exit_code": exit_code,
        "checks": [
            {"name": name, "status": statuses.get(name, "passed"), "reason": "private-test-message"}
            for name in codex_stop.CHECKS
        ],
    }


class StopHookTests(unittest.TestCase):
    @staticmethod
    def stop(checked, active=False, db="0"):
        with patch.object(codex_stop, "run_check", return_value=checked) as run:
            decision = codex_stop.handle({"hook_event_name": "Stop", "stop_hook_active": active}, db)
        run.assert_called_once_with(db == "1")
        return decision

    def test_pass_reports_actual_db_scope(self):
        basic = self.stop(report())
        self.assertIn("PostgreSQL 미실행", basic["systemMessage"])
        self.assertNotIn("decision", basic)
        full = self.stop(report(checks={"postgres": "passed"}), db="1")
        self.assertIn("PostgreSQL 통과", full["systemMessage"])

    def test_failed_check_gets_one_continuation_without_sensitive_output(self):
        failure = report("failed", {"unit_http_arch": "failed"})
        test_name = "tests.test_new_booking_feature.BookingRules.test_last_seat"
        failure[1]["checks"][2]["failed_tests"] = [test_name, "private-test-message", {"raw": "secret"}]
        first = self.stop(failure)
        self.assertEqual(first["decision"], "block")
        self.assertIn("unit_http_arch", first["reason"])
        self.assertIn(test_name, first["reason"])
        self.assertNotIn("private-test-message", json.dumps(first, ensure_ascii=False))
        repeated = self.stop(failure, active=True)
        self.assertIs(repeated["continue"], False)
        self.assertIn("재시도", repeated["systemMessage"])
        self.assertNotIn("decision", repeated)

    def test_successful_continuation_may_finish(self):
        result = self.stop(report(), active=True)
        self.assertNotIn("decision", result)
        self.assertNotIn("stopReason", result)

    def test_blocked_environment_and_timeout_go_to_human(self):
        blocked = self.stop(report("blocked", {"postgres": "blocked"}), db="1")
        self.assertIs(blocked["continue"], False)
        self.assertIn("postgres", blocked["stopReason"])
        with patch.object(codex_stop, "run_check", side_effect=subprocess.TimeoutExpired("check", 90)):
            timeout = codex_stop.handle({"hook_event_name": "Stop", "stop_hook_active": False}, "0")
        self.assertIs(timeout["continue"], False)

    def test_timeouts_or_missing_environment_take_priority_over_retry(self):
        limited = report("failed", {"unit_http_arch": "failed"})
        limited[1]["checks"][2]["reason"] = "timeout"
        mixed = report("failed", {"ruff": "failed", "unit_http_arch": "blocked"})
        for checked in [limited, mixed]:
            result = self.stop(checked)
            self.assertIs(result["continue"], False)
            self.assertNotIn("decision", result)

    def test_corrupt_partial_or_inconsistent_report_cannot_pass(self):
        wrong_rc = (1, report()[1])
        bad_id = report()
        bad_id[1]["checks"][0]["name"] = "private-test-message"
        missing = report()
        missing[1]["checks"].pop()
        for checked in [wrong_rc, missing, bad_id, report(checks={"ruff": "not_run"}), (0, [])]:
            with self.subTest(checked=checked):
                result = self.stop(checked)
                self.assertIs(result["continue"], False)
                self.assertNotIn("private-test-message", str(result))
        self.assertIs(self.stop(report(), db="1")["continue"], False)

    def test_invalid_event_or_db_option_never_starts_checker(self):
        with patch.object(codex_stop, "run_check") as run:
            for event, option in [
                ({"hook_event_name": "SessionStart", "stop_hook_active": False}, "0"),
                ({"hook_event_name": "Stop"}, "0"),
                ({"hook_event_name": "Stop", "stop_hook_active": "false"}, "0"),
                ({"hook_event_name": "Stop", "stop_hook_active": False}, "maybe"),
            ]:
                self.assertIs(codex_stop.handle(event, option)["continue"], False)
        run.assert_not_called()

    @unittest.skipUnless(shutil.which("git"), "the optional hook runs in a Git checkout")
    def test_configured_command_finds_project_from_nested_working_directory(self):
        source = codex_stop.SOURCE
        config = json.loads((source / ".codex/hooks.json").read_text(encoding="utf-8"))
        hook = config["hooks"]["Stop"][0]["hooks"][0]
        command = (
            f'"{os.environ["COMSPEC"]}" /d /s /c "{hook["commandWindows"]}"'
            if os.name == "nt" else ["sh", "-c", hook["command"]]
        )
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        env["INIT_HOOK_DB"] = "0"
        with tempfile.TemporaryDirectory(prefix="codex hook ") as directory:
            root = Path(directory)
            subprocess.run(["git", "init", "--quiet", str(root)], env=env, check=True)
            scripts = root / "harness"
            scripts.mkdir(parents=True)
            shutil.copyfile(source / "harness/codex_stop.py", scripts / "codex_stop.py")
            (scripts / "__init__.py").touch()
            # This isolated fixture cannot invoke the actual checker's tests recursively.
            (scripts / "validate.py").write_text(
                "import json\nprint(json.dumps(" + repr(report()[1]) + "))\n", encoding="utf-8"
            )
            checked = subprocess.run(
                command, cwd=scripts, timeout=20, check=True,
                input=b'{"hook_event_name":"Stop","stop_hook_active":false}',
                capture_output=True, env=env,
            )
        self.assertIn("PostgreSQL 미실행", json.loads(checked.stdout)["systemMessage"])
