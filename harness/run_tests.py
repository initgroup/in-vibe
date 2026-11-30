"""A skipped, empty or unexpectedly failing acceptance suite does not pass."""
import argparse
import sys
import unittest
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require", action="append", default=[], help="module with at least one acceptance test")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    suite = unittest.defaultTestLoader.discover(str(root / "tests"), top_level_dir=str(root))
    def tests_in(group):
        for test in group:
            if isinstance(test, unittest.TestSuite):
                yield from tests_in(test)
            else:
                yield test

    found = {case.__class__.__module__ for case in tests_in(suite)}
    missing = sorted(set(args.require) - found)
    if missing:
        print("Missing required acceptance tests:", ", ".join(missing), file=sys.stderr)
        return 2
    result = unittest.TextTestRunner(verbosity=2, stream=sys.stderr).run(suite)
    if not result.wasSuccessful():
        return 1
    return 2 if not result.testsRun or result.skipped or result.expectedFailures else 0


if __name__ == "__main__":
    raise SystemExit(main())
