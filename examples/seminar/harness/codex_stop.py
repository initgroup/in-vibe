"""Synchronous Stop hook. The trusted Codex runtime starts the local validator."""

import json
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
CHECKS = ("project_policy", "ruff", "unit_http_arch", "postgres")
EXIT_CODES = {"passed": 0, "failed": 1, "blocked": 2}
STATUSES = {"passed", "failed", "blocked", "not_run"}
MAX_EVENT_BYTES = 4 * 1024 * 1024
TEST_ID = re.compile(
    r"tests\.(?:[a-z][a-z0-9_]{0,63}\.){0,5}test_[A-Za-z0-9_]{1,80}"
    r"\.[A-Za-z_][A-Za-z0-9_]{0,79}\.(?:test_[A-Za-z0-9_]{1,100}|setUpClass|tearDownClass)"
)


def handoff(message):
    # A nonzero process exit alone is not an instruction for Codex to stop.
    notice = f"검증 보류 · 담당자 확인 필요. {message}"
    return {"continue": False, "stopReason": notice, "systemMessage": notice}


def run_check(use_db):
    interpreter = SOURCE / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    command = [
        str(interpreter) if interpreter.is_file() else sys.executable,
        "-B", str(SOURCE / "harness/validate.py"), "--json",
    ]
    if use_db:
        command.append("--db")
    # The checker supervises individual checks; this outer limit covers the entire invocation.
    with subprocess.Popen(
        command,
        cwd=SOURCE,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=os.name != "nt",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    ) as child:
        try:
            stdout, _ = child.communicate(timeout=150 if use_db else 90)
        except subprocess.TimeoutExpired:
            try:
                if os.name == "nt":
                    # check.py starts test processes. Terminate only this check's tree.
                    taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/taskkill.exe"
                    subprocess.run(
                        [str(taskkill), "/PID", str(child.pid), "/T", "/F"],
                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL, timeout=5, check=False,
                    )
                else:
                    os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            finally:
                child.kill()
            raise
    return child.returncode, json.loads(stdout)


def validate_report(report, exit_code, use_db):
    if not isinstance(report, dict) or type(report.get("schema_version")) is not int:
        raise ValueError("unrecognized report")
    if report["schema_version"] != 1 or type(report.get("exit_code")) is not int:
        raise ValueError("unrecognized report schema")
    status = report.get("status")
    if status not in EXIT_CODES or EXIT_CODES[status] != exit_code or report["exit_code"] != exit_code:
        raise ValueError("inconsistent exit status")
    results = {}
    needs_human = []
    if not isinstance(report.get("checks"), list):
        raise ValueError("missing checks")
    for item in report["checks"]:
        if not isinstance(item, dict):
            raise ValueError("invalid check")
        name, result = item.get("name"), item.get("status")
        if name not in CHECKS or name in results or result not in STATUSES:
            raise ValueError("unexpected check")
        results[name] = result
        if result == "blocked" or item.get("reason") == "timeout":
            needs_human.append(name)
    if set(results) != set(CHECKS):
        raise ValueError("incomplete report")
    if status == "passed":
        required = {name: "passed" for name in CHECKS}
        required["postgres"] = "passed" if use_db else "not_run"
        if results != required:
            raise ValueError("incomplete pass")
    elif status not in results.values():
        raise ValueError("missing evidence")
    if needs_human:
        return "blocked", needs_human
    return status, [name for name in CHECKS if results[name] == status]


def handle(event, db_option):
    if not isinstance(event, dict) or event.get("hook_event_name") != "Stop":
        return handoff("동기 Stop 이벤트 입력을 확인하세요.")
    if type(event.get("stop_hook_active")) is not bool:
        return handoff("재시도 상태를 확인할 수 없습니다.")
    if db_option not in {"0", "1"}:
        return handoff("INIT_HOOK_DB를 0 또는 1로 지정하세요.")
    use_db = db_option == "1"
    try:
        exit_code, report = run_check(use_db)
        status, checks = validate_report(report, exit_code, use_db)
    except subprocess.TimeoutExpired:
        return handoff("검사 실행 시간 한도에 도달했습니다.")
    except (OSError, ValueError, TypeError):
        return handoff("검사 실행 환경 또는 결과 형식을 확인하세요.")

    if status == "passed":
        scope = "PostgreSQL 통과" if use_db else "PostgreSQL 미실행"
        return {"systemMessage": f"요청한 로컬 검사 통과 · {scope}. 병합·배포는 별도 승인입니다."}
    if status == "blocked":
        return handoff("환경·시간 제한을 확인하세요. 검사: " + ", ".join(checks))
    if event["stop_hook_active"]:
        return handoff("한 차례 재시도 후에도 실패했습니다. 검사: " + ", ".join(checks))
    command = "python harness/validate.py" + (" --db" if use_db else "")
    test_ids = []
    for check in report["checks"]:
        candidates = check.get("failed_tests")
        if check["name"] in checks and isinstance(candidates, list):
            test_ids.extend(v for v in candidates if isinstance(v, str) and TEST_ID.fullmatch(v))
    detail = " 확인할 테스트: " + ", ".join(test_ids[:3]) + "." if test_ids else ""
    # Only report known check names and validated test identifiers, never raw logs or exceptions.
    return {
        "decision": "block",
        "reason": (
            f"실패한 검사: {', '.join(checks)}.{detail} 저장소 루트에서 {command} 실행 결과를 확인하세요. "
            "합의한 기대값을 보존하고 해당 실패를 수정한 뒤 검사를 다시 받으세요. 자동 재시도는 한 번입니다."
        ),
    }


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_EVENT_BYTES + 1)
        if len(raw) > MAX_EVENT_BYTES:
            raise ValueError("event too large")
        event = json.loads(raw)
    except (ValueError, OSError, RecursionError):
        result = handoff("이벤트를 읽을 수 없습니다.")
    else:
        result = handle(event, os.environ.get("INIT_HOOK_DB", "0"))
    print(json.dumps(result, ensure_ascii=True))


if __name__ == "__main__":
    main()
