"""Local and CI entry point. The DB suite uses a newly generated schema."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description="워크숍 품질 검사")
    parser.add_argument(
        "--db", action="store_true", help="현재 PG 설정에 격리 스키마를 만들어 DB 테스트"
    )
    args = parser.parse_args()
    commands = [
        ["ruff", "check", "."],
        ["unittest", "-v", "tests.test_domain", "tests.test_web", "tests.test_architecture"],
    ]
    if args.db:
        commands.append(["unittest", "-v", "tests.test_postgres"])
    for command in commands:
        print(f"검사: python -m {' '.join(command)}", flush=True)
        subprocess.run([sys.executable, "-m", *command], cwd=ROOT, check=True)
    print("요청한 검사 통과")


if __name__ == "__main__":
    main()
