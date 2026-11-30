import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from harness import codex_stop, context, project, validate


class ContextTests(unittest.TestCase):
    def test_task_uses_only_its_reviewed_documents(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "docs").mkdir()
            for name in ["AGENTS.md", "docs/a.md", "docs/b.md"]:
                (root / name).write_text(name, encoding="utf-8")
            cfg = {"project": {"name": "demo", "context_limit": 2048}, "context": {
                "common": ["AGENTS.md"], "tasks": {"plan": ["docs/a.md"], "fix": ["docs/b.md"]}}}
            plan = context.packet(root, cfg, "plan")
            self.assertIn("## docs/a.md (", plan)
            self.assertNotIn("## docs/b.md (", plan)
            self.assertEqual(plan, context.packet(root, cfg, "plan"))

    def test_missing_private_external_and_oversize_documents_fail(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "AGENTS.md").write_text("test", encoding="utf-8")
            for invalid in [".env", "../elsewhere.md", "docs/.private/x.md", "docs/a.txt", "docs/missing.md", "C:/x.md"]:
                with self.subTest(name=invalid), self.assertRaises(ValueError):
                    context.context_file(root, invalid)
            cfg = {"project": {"name": "demo", "context_limit": 5},
                   "context": {"common": ["AGENTS.md"], "tasks": {"fix": ["AGENTS.md"]}}}
            with self.assertRaises(ValueError):
                context.packet(root, cfg, "fix")


class GateTests(unittest.TestCase):
    def command(self, rc, blocked=()):
        return {"argv": ["{python}", "-c", f"raise SystemExit({rc})"], "timeout": 5, "blocked_codes": list(blocked)}

    def test_reports_failed_blocked_and_omitted_separately(self):
        specs = {"one": self.command(1), "two": self.command(2, [2]), "three": self.command(0)}
        cfg = {"profiles": {"default": ["one"], "integration": ["one", "two"]}, "checks": specs}
        for profile, expected_code, states in [
            ("default", 1, ["failed", "not_run", "not_run"]),
            ("integration", 2, ["failed", "blocked", "not_run"]),
        ]:
            with self.subTest(profile=profile):
                result = validate.verify(project.ROOT, cfg, profile)
                self.assertEqual(result["exit_code"], expected_code)
                self.assertEqual([c["status"] for c in result["checks"]], states)

    def test_missing_tool_and_timeout_are_blocked_without_raw_logs(self):
        for args, timeout, reason in [
            (["not-a-template-executable-4c9a"], 2, "cannot_run"),
            (["{python}", "-c", "import time;time.sleep(4)"], 1, "timeout"),
        ]:
            result = validate.run_check(project.ROOT, "probe", {"argv": args, "timeout": timeout}, False)
            self.assertEqual((result["status"], result["reason"]), ("blocked", reason))

    def test_unknown_profiles_and_duplicate_check_names_are_rejected(self):
        cfg = project.load()
        with self.assertRaises(ValueError):
            validate.verify(project.ROOT, cfg, "nonexistent")
        with TemporaryDirectory() as name:
            root = Path(name)
            text = (project.ROOT / "project.toml").read_text(encoding="utf-8")
            text = text.replace("[profiles]", '[profiles]\\ninvalid_duplicate = ["does_not_exist", "does_not_exist"]')
            (root / "project.toml").write_text(text, encoding="utf-8")
            with self.assertRaises(ValueError):
                project.load(root)

    def test_stop_retry_once_and_handoff(self):
        def callback(state):
            return lambda: {"status": state, "checks": [{"name": "unit", "status": state}]}
        event = {"hook_event_name": "Stop", "stop_hook_active": False}
        self.assertEqual(codex_stop.respond(event, callback("failed"))["decision"], "block")
        self.assertFalse(codex_stop.respond(event, callback("blocked"))["continue"])
        event["stop_hook_active"] = True
        self.assertFalse(codex_stop.respond(event, callback("failed"))["continue"])
        self.assertIn("systemMessage", codex_stop.respond(event, callback("passed")))
        self.assertFalse(codex_stop.respond({}, lambda: self.fail("invalid event invoked gate"))["continue"])
