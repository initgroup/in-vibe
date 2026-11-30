import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from harness import project
from tools import new_project


class ScaffoldTests(unittest.TestCase):
    def test_new_project_exports_only_starter_and_runs_without_examples(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp).resolve() / "new project"
            new_project.create(project.ROOT, target)
            with self.assertRaises(FileExistsError):
                new_project.create(project.ROOT, target)
            self.assertFalse((target / "examples").exists())
            self.assertFalse((target / ".git").exists())
            self.assertFalse((target / ".env").exists())
            self.assertFalse((target / "tools/new_project.py").exists())
            for script, args in [("harness/validate.py", ["--profile", "ci", "--verbose"]), ("harness/context.py", ["--task", "fix"])]:
                result = subprocess.run([sys.executable, "-B", script, *args], cwd=target, capture_output=True,
                                        timeout=15)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_starter_does_not_overwrite_existing_files(self):
        with TemporaryDirectory() as tmp:
            file = Path(tmp) / "used"
            file.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                new_project.create(project.ROOT, file)
            self.assertEqual(file.read_text(encoding="utf-8"), "keep")
