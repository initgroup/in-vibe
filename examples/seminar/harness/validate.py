"""Run the same checks locally and in CI. JSON results contain no child process logs."""

import argparse
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

if __package__:
    from .check_db import TestDatabaseUnavailable, database_ready, require_test_database
    from .run_suite import SAFE_TEST
    from .security import inspect_project
else:
    from check_db import TestDatabaseUnavailable, database_ready, require_test_database
    from run_suite import SAFE_TEST
    from security import inspect_project

ROOT = Path(__file__).resolve().parents[1]
CORE_DEPENDENCIES = (
    "fastapi", "starlette", "httpx", "jinja2", "python_multipart", "dotenv",
    "psycopg", "psycopg_pool",
)


def check_result(name, status, reason, **details):
    return {"name": name, "status": status, "reason": reason, **details}


def safe_suite_fields(data):
    fields = ("tests_run", "failed_count", "skipped_count")
    if not isinstance(data, dict) or any(type(data.get(k)) is not int or data[k] < 0 for k in fields):
        raise ValueError("bad_counts")
    safe = {k: data[k] for k in fields}
    for key in ("failed_tests", "skipped_tests"):
        items = data.get(key)
        if not isinstance(items, list) or not all(
            isinstance(item, str) and (SAFE_TEST.fullmatch(item) or item == "unittest.unidentified")
            for item in items
        ):
            raise ValueError("bad_ids")
        safe[key] = items[:100]
    return safe


def safe_lint_fields(data):
    if not isinstance(data, list):
        raise ValueError("bad_lint_report")
    findings = []
    for item in data[:100]:
        if not isinstance(item, dict):
            continue
        path, rule, location = item.get("filename"), item.get("code"), item.get("location")
        if not isinstance(path, str) or not isinstance(rule, str) or not isinstance(location, dict):
            continue
        row = location.get("row")
        if not re.fullmatch(r"[A-Z]+\d+", rule) or type(row) is not int or row <= 0:
            continue
        try:
            relative = Path(path).resolve().relative_to(ROOT).as_posix()
        except (OSError, ValueError):
            continue
        if re.fullmatch(r"[A-Za-z0-9_./-]+", relative):
            findings.append({"rule": rule, "file": relative, "line": row})
    return {"findings": findings}


def run_command(name, argv, timeout, *, is_suite=False):
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("PG") and key.upper() != "DATABASE_URL"}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        completed = subprocess.run(
            argv, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        return check_result(name, "failed", "timeout")
    except OSError:
        return check_result(name, "blocked", "cannot_start")
    try:
        data = json.loads(completed.stdout)
        details = safe_suite_fields(data) if is_suite else safe_lint_fields(data)
    except (UnicodeError, ValueError, TypeError):
        return check_result(name, "blocked", "invalid_checker_report")
    if is_suite:
        if details["failed_count"]:
            return check_result(name, "failed", "test_failure", **details)
        if not details["tests_run"] or details["skipped_count"] or completed.returncode == 2:
            return check_result(name, "blocked", "required_tests_not_executed", **details)
    if completed.returncode == 0:
        return check_result(name, "passed", "completed", **details)
    return check_result(name, "failed", "nonzero_exit", **details)


def missing_dependencies(modules):
    return [name for name in modules if importlib.util.find_spec(name) is None]


def test_suite(name, suite, time_limit):
    absent = missing_dependencies(CORE_DEPENDENCIES)
    if absent:
        return check_result(name, "blocked", "install_dev_requirements", missing=absent)
    return run_command(
        name, [sys.executable, "-B", "-m", "harness.run_suite", suite], time_limit, is_suite=True,
    )


def postgres_check(requested):
    if not requested:
        return check_result("postgres", "not_run", "not_requested")
    try:
        target = require_test_database()
        if missing_dependencies(("psycopg", "psycopg_pool")):
            return check_result("postgres", "blocked", "install_dev_requirements")
        database_ready(target)
    except TestDatabaseUnavailable as exc:
        return check_result("postgres", "blocked", str(exc))
    except (ImportError, OSError):
        return check_result("postgres", "blocked", "test_db_preflight_unavailable")
    return test_suite("postgres", "postgres", 60)


def report(with_db):
    findings = inspect_project(ROOT)
    policy = (
        check_result("project_policy", "failed", "policy_violation", findings=findings)
        if findings else check_result("project_policy", "passed", "completed")
    )
    ruff = (
        check_result("ruff", "blocked", "install_dev_requirements", missing=["ruff"])
        if missing_dependencies(("ruff",)) else
        run_command("ruff", [sys.executable, "-B", "-m", "ruff", "check", "--no-cache",
                            "--output-format=json", "."], 20)
    )
    checks = [policy, ruff, test_suite("unit_http_arch", "core", 45), postgres_check(with_db)]
    statuses = {row["status"] for row in checks}
    if "failed" in statuses:
        status, exit_code = "failed", 1
    elif "blocked" in statuses:
        status, exit_code = "blocked", 2
    else:
        status, exit_code = "passed", 0
    return {"schema_version": 1, "status": status, "exit_code": exit_code, "checks": checks}


def main():
    parser = argparse.ArgumentParser(description="세미나 스타터의 필수 검사")
    parser.add_argument("--db", action="store_true", help="분리된 로컬 시험 DB 검사도 필수로 실행")
    parser.add_argument("--json", action="store_true", help="단일 JSON 결과 출력")
    args = parser.parse_args()
    result = report(args.db)
    if args.json:
        print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    else:
        for item in result["checks"]:
            print(f"{item['name']}: {item['status']} ({item['reason']})")
            if "tests_run" in item:
                print(f"  ran={item['tests_run']} failed={item['failed_count']} skipped={item['skipped_count']}")
                for field in ("failed_tests", "skipped_tests"):
                    for test_id in item[field]:
                        print(f"  {field}: {test_id}")
            for finding in item.get("findings", []):
                print(f"  {finding['file']}:{finding['line']} {finding['rule']}")
        print(f"result: {result['status']} (exit {result['exit_code']})")
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
