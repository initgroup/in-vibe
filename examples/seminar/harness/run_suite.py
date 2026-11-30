"""Internal entry point. Required checks that were skipped cannot pass the gate."""

import json
import os
import re
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

CORE_TESTS = (
    "tests.test_domain", "tests.test_web", "tests.test_architecture",
    "tests.test_checks", "tests.test_codex_stop", "tests.test_controller",
)
SAFE_TEST = re.compile(
    r"tests\.(?:[a-z][a-z0-9_]{0,63}\.){0,5}test_[A-Za-z0-9_]{1,80}\."
    r"[A-Za-z_][A-Za-z0-9_]{0,79}\.(?:test_[A-Za-z0-9_]{1,100}|setUpClass|tearDownClass)\Z"
)
FIXTURE_ERROR = re.compile(r"(setUpClass|tearDownClass) \((tests\.(?:\w+\.)*test_\w+\.\w+)\)\Z", re.ASCII)
TESTS = Path(__file__).resolve().parents[1] / "tests"


def module_names(group, directory=TESTS):
    """Keep required suites and pick up new acceptance tests in the appropriate gate."""
    is_db = group == "postgres"
    required = {"tests.test_postgres"} if is_db else set(CORE_TESTS)
    for path in directory.rglob("test_*.py"):
        if path.stem.startswith("test_postgres") == is_db:
            parts = path.relative_to(directory).with_suffix("").parts
            required.add(".".join(("tests", *parts)))
    return sorted(required)


def safe_test_id(test):
    base = getattr(test, "test_case", test)
    name = base.id()
    if SAFE_TEST.fullmatch(name):
        return name
    match = FIXTURE_ERROR.fullmatch(name)
    return match[2] + "." + match[1] if match else "unittest.unidentified"


def suite_summary(result):
    failures = [case for case, _ in result.failures + result.errors] + result.unexpectedSuccesses
    skipped = [case for case, _ in result.skipped + result.expectedFailures]
    return {
        "tests_run": result.testsRun,
        "failed_count": len(failures),
        "skipped_count": len(skipped),
        "failed_tests": sorted({safe_test_id(case) for case in failures}),
        "skipped_tests": sorted({safe_test_id(case) for case in skipped}),
    }


def verdict(result):
    if not result.wasSuccessful():
        return 1
    if result.testsRun == 0 or result.skipped or result.expectedFailures:
        return 2
    return 0


def main(args):
    if len(args) != 1 or args[0] not in {"core", "postgres"}:
        return 2
    # Test failure strings may contain request headers, passwords or an entire connection URL.
    with open(os.devnull, "w", encoding="utf-8") as sink, redirect_stdout(sink), redirect_stderr(sink):
        suite = unittest.defaultTestLoader.loadTestsFromNames(module_names(args[0]))
        result = unittest.TextTestRunner(stream=sink).run(suite)
    print(json.dumps(suite_summary(result), ensure_ascii=True))
    return verdict(result)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
