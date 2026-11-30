"""A trusted Stop event runs the same gate as the terminal with one bounded retry."""
import json
import sys

if __package__:
    from .project import ROOT, load
    from .validate import verify
else:
    from project import ROOT, load
    from validate import verify


def handoff(reason):
    return {"continue": False, "stopReason": reason, "systemMessage": reason}


def respond(event, run):
    if not isinstance(event, dict) or event.get("hook_event_name") != "Stop" or type(event.get("stop_hook_active")) is not bool:
        return handoff("Stop 이벤트 또는 재시도 상태를 확인해 주세요.")
    result = run()
    if result["status"] == "passed":
        return {"systemMessage": "기본 프로필 검사 통과. CI·배포 승인 상태는 별도로 확인합니다."}
    affected = ", ".join(row["name"] for row in result["checks"] if row["status"] in {"failed", "blocked"})
    if result["status"] == "failed" and not event["stop_hook_active"]:
        return {"decision": "block", "reason": f"실패 검사 {affected}. 같은 입력으로 원인을 재현하고 허용된 범위를 수정하세요. python harness/validate.py --verbose 로 재검사하세요."}
    return handoff(f"담당자 확인이 필요합니다. 검사 {affected}, 상태 {result['status']}.")


def main():
    try:
        raw = sys.stdin.buffer.read(4194305)
        if len(raw) > 4194304:
            raise ValueError("oversized event")
        result = respond(json.loads(raw), lambda: verify(ROOT, load(), "default"))
    except (OSError, ValueError, RecursionError):
        result = handoff("검사 설정 또는 이벤트를 읽을 수 없습니다.")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
