"""Run the project gate, optionally asking the user's Codex CLI for a bounded app repair."""

import argparse
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

if __package__:
    from .codex_stop import TEST_ID, validate_report
else:
    from codex_stop import TEST_ID, validate_report

SOURCE = Path(__file__).resolve().parents[1]
VERIFIER = [sys.executable, "-B", str(SOURCE / "harness/validate.py"), "--json"]
REVIEW_CODES = {"changed_contract", "missing_acceptance", "ambiguous_requirement", "unexpected_change"}


def protected_files():
    """Detect a changed acceptance contract before executing the next check."""
    result = {}
    paths = [SOURCE / name for name in (
        ".github", ".codex", ".githooks", "harness", "scripts", "tests", "migrations", "docs",
        "AGENTS.md", "ARCHITECTURE.md", "README.md", ".env.example",
        "pyproject.toml", "requirements.txt", "requirements-dev.txt", "compose.yaml",
    )]
    for path in paths:
        files = path.rglob("*") if path.is_dir() else [path]
        for file in files:
            if file.is_file() and "__pycache__" not in file.parts and file.suffix != ".pyc":
                result[file.relative_to(SOURCE).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    return result


def invoke(command, deadline, *, prompt=None, env=None):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    capture = prompt is None
    with subprocess.Popen(
        command, cwd=SOURCE, stdin=subprocess.PIPE if prompt else subprocess.DEVNULL,
        stdout=subprocess.PIPE if capture else subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        text=True, encoding="utf-8", errors="replace", env=env,
        start_new_session=os.name != "nt",
    ) as child:
        try:
            output, _ = child.communicate(prompt, timeout=remaining)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            if child.poll() is None:
                if os.name == "nt":
                    taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/taskkill.exe"
                    try:
                        subprocess.run([str(taskkill), "/PID", str(child.pid), "/T", "/F"],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5, check=False)
                    except (OSError, subprocess.TimeoutExpired):
                        pass
                else:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                if child.poll() is None:
                    child.kill()
            child.communicate()
            if isinstance(exc, KeyboardInterrupt):
                raise
            raise TimeoutError from exc
        return child.returncode, output or ""


def verify(use_db, deadline):
    code, output = invoke(VERIFIER + (["--db"] if use_db else []), deadline,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    report = json.loads(output)
    status, _ = validate_report(report, code, use_db)
    checks = {row["name"]: row["status"] for row in report["checks"]}
    ids = []
    for row in report["checks"]:
        if row["status"] == "failed" and isinstance(row.get("failed_tests"), list):
            ids.extend(test for test in row["failed_tests"] if isinstance(test, str) and TEST_ID.fullmatch(test))
    return (2 if status == "blocked" else code), checks, sorted(set(ids))[:100]


def changed_source_files(deadline):
    """Collect paths only, including staged, unstaged and new application files."""
    git = shutil.which("git")
    if not git:
        return None
    code, output = invoke([git, "status", "--porcelain=v1", "-z", "--no-renames",
                           "--untracked-files=all", "--", "src/"], deadline)
    if code:
        return None
    return sorted({part[3:] for part in output.split("\0")
                   if part[3:].startswith("src/") and part[3:].isprintable()})


def codex_cli():
    if os.name == "nt":
        return shutil.which("codex.exe") or shutil.which("codex.cmd")
    return shutil.which("codex")


def agent_environment():
    return {k: v for k, v in os.environ.items()
            if not k.upper().startswith(("PG", "TEST_PG", "SEMINAR_STAFF_KEY", "DATABASE_URL"))}


def request_repair(executable, failed, deadline):
    prompt = (
        "인아이티 세미나 신청 앱의 검사가 실패했습니다. 실패한 검사: " + ", ".join(failed) +
        ". 루트 AGENTS.md, ARCHITECTURE.md, docs/의 인수 기준과 관련 tests/를 읽고 실패를 재현하세요. "
        "기존 기대값을 유지하면서 원인이 확인된 한 가지 변경만 src/ 아래에 적용하세요. "
        "검사·지침·권한·운영 설정 수정과 Git 게시 또는 배포는 범위 밖입니다. "
        "정책이 불분명하면 파일을 수정하지 말고 담당자 판단을 요청하세요."
    )
    code, _ = invoke([executable, "exec", "--sandbox", "workspace-write", "-"],
                     deadline, prompt=prompt, env=agent_environment())
    return code


def request_review(executable, deadline):
    """Run an independent read-only session. Persist only validated finding codes."""
    prompt = (
        "독립 검토자입니다. 루트 AGENTS.md, ARCHITECTURE.md, docs/의 합의한 인수 기준을 읽으세요. "
        "git status와 변경 내용 및 관련 src/와 tests/를 대조하세요. 변경이 없으면 현재 구현을 검토하세요. "
        "테스트 완화, 요구 미충족, 모호한 정책 또는 범위 밖 변경이 있으면 human_review를 선택하세요. "
        "문제가 없으면 approved와 빈 findings를 반환하세요. 파일 수정·커밋·배포는 허용하지 않습니다."
    )
    with tempfile.TemporaryDirectory(prefix="in-vibe-review-") as directory:
        output = Path(directory) / "review.json"
        code, _ = invoke([
            executable, "exec", "--sandbox", "read-only",
            "--output-schema", str(SOURCE / "harness/review.schema.json"),
            "-o", str(output), "-",
        ], deadline, prompt=prompt, env=agent_environment())
        if code or not output.is_file() or output.stat().st_size > 4096:
            raise ValueError("review_unavailable")
        data = json.loads(output.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"decision", "findings"}:
        raise ValueError("invalid_review")
    decision, findings = data["decision"], data["findings"]
    if decision not in ("approved", "human_review") or not isinstance(findings, list):
        raise ValueError("invalid_review")
    if not all(isinstance(item, str) and item in REVIEW_CODES for item in findings):
        raise ValueError("invalid_findings")
    if (decision == "approved") != (not findings):
        raise ValueError("inconsistent_review")
    return {"decision": decision, "findings": sorted(set(findings))}


def write_record(path, record):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def operate(args):
    folder = SOURCE / ".harness" / "controller"
    folder.mkdir(parents=True, exist_ok=True)
    run_id = uuid4().hex
    path = folder / f"{run_id}.json"
    record = {"run": run_id, "db_requested": args.db, "checks": [], "failed_tests": [],
              "changed_source_files": None, "repair_calls": 0,
              "review_requested": args.review, "review": None, "state": "checking"}
    deadline = time.monotonic() + args.seconds
    write_record(path, record)
    try:
        contract = protected_files()
        while True:
            if contract != protected_files():
                return finish(path, record, "human_review_contract_changed", 1)
            code, checks, failed_tests = verify(args.db, deadline)
            record["checks"].append(checks)
            record["failed_tests"].append(failed_tests)
            record["changed_source_files"] = changed_source_files(deadline)
            if code == 0:
                if args.review:
                    executable = codex_cli()
                    if not executable:
                        return finish(path, record, "codex_cli_unavailable", 2)
                    record["state"] = "reviewing"
                    write_record(path, record)
                    record["review"] = request_review(executable, deadline)
                    if contract != protected_files():
                        return finish(path, record, "human_review_contract_changed", 1)
                    if record["review"]["decision"] == "human_review":
                        return finish(path, record, "human_review", 1)
                return finish(path, record, "verified", 0)
            if code == 2 or "blocked" in checks.values():
                return finish(path, record, "setup_required", 2)
            if not args.codex or record["repair_calls"] >= args.attempts:
                return finish(path, record, "human_review", 1)
            executable = codex_cli()
            if not executable:
                return finish(path, record, "codex_cli_unavailable", 2)
            failed = [name for name, status in checks.items() if status == "failed"]
            if not failed:
                return finish(path, record, "human_review", 1)
            record["repair_calls"] += 1
            record["state"] = "repairing"
            write_record(path, record)
            if request_repair(executable, [*failed, *failed_tests[:8]], deadline):
                return finish(path, record, "codex_call_failed", 1)
            record["state"] = "rechecking"
            write_record(path, record)
    except (TimeoutError, KeyboardInterrupt):
        return finish(path, record, "human_review_interrupted", 1)
    except (OSError, ValueError, KeyError, TypeError):
        return finish(path, record, "verification_unavailable", 2)


def finish(path, record, state, code):
    record["state"] = state
    write_record(path, record)
    print(f"{state}  |  {path.relative_to(SOURCE).as_posix()}")
    return code


def main():
    parser = argparse.ArgumentParser(description="검사, 선택적 Codex 수정, 동일 명령 재검사")
    parser.add_argument("--db", action="store_true", help="지정한 로컬 시험 DB 포함")
    parser.add_argument("--codex", action="store_true", help="실패 시 기존 Codex CLI 호출을 허용")
    parser.add_argument("--review", action="store_true", help="검사 통과 뒤 읽기 전용 Codex가 인수 기준과 변경을 한 번 대조")
    parser.add_argument("--attempts", type=int, choices=range(1, 4), default=1,
                        help="최대 수정 호출 수 (기본 1, 선택한 독립 검토는 별도 한 번)")
    parser.add_argument("--seconds", type=int, default=180, help="검사와 수정을 합친 시간 한도 (기본 180초)")
    args = parser.parse_args()
    if not 1 <= args.seconds <= 900:
        parser.error("--seconds 범위는 1~900초입니다.")
    return operate(args)


if __name__ == "__main__":
    raise SystemExit(main())
