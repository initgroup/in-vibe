"""Run a deliberate regression then a correction in a disposable stdlib-only fixture."""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

FIXTURE = """from runpy import run_path
import unittest
can_register = run_path('registration.py')['can_register']

class RegistrationAcceptance(unittest.TestCase):
    def test_closed_registration_with_one_free_seat(self):
        self.assertFalse(can_register(remaining=1, registration_open=False))

    def test_open_registration_with_one_free_seat(self):
        self.assertTrue(can_register(remaining=1, registration_open=True))

if __name__ == '__main__':
    unittest.main()
"""
BEFORE = "def can_register(remaining, registration_open):\n    return remaining > 0\n"
AFTER = "def can_register(remaining, registration_open):\n    return registration_open and remaining > 0\n"


def run_drill():
    with tempfile.TemporaryDirectory(prefix="seminar-drill-") as directory:
        root = Path(directory)
        (root / "acceptance.py").write_text(FIXTURE, encoding="utf-8")
        codes = []
        for implementation in (BEFORE, AFTER):
            (root / "registration.py").write_text(implementation, encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", "-B", "acceptance.py"],
                cwd=root, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=8, check=False,
            )
            codes.append(result.returncode)
    return codes


def main():
    try:
        before, after = run_drill()
    except (OSError, subprocess.TimeoutExpired):
        print(json.dumps({"status": "blocked", "reason": "fixture_execution_unavailable"}))
        return 2
    ok = (before, after) == (1, 0)
    print(json.dumps({
        "status": "passed" if ok else "failed",
        "case": "closed_with_one_free_seat",
        "expected": "reject",
        "before_exit": before,
        "after_exit": after,
        "scope": "temporary_fixture_only",
    }, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
