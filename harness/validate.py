"""Execute repository-declared checks and produce bounded evidence without raw logs."""
import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

if __package__:
    from .project import ROOT, load
else:
    from project import ROOT, load


def run_check(root, name, spec, verbose):
    argv = [sys.executable if arg == "{python}" else arg for arg in spec["argv"]]
    start = time.monotonic()
    output = sys.stderr if verbose else subprocess.DEVNULL
    code = None
    try:
        with subprocess.Popen(argv, cwd=root, stdin=subprocess.DEVNULL, stdout=output, stderr=output,
                              start_new_session=os.name != "nt") as proc:
            try:
                code = proc.wait(timeout=spec["timeout"])
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    killer = Path(os.environ["SystemRoot"]) / "System32/taskkill.exe"
                    subprocess.run([str(killer), "/PID", str(proc.pid), "/T", "/F"], check=False,
                                   capture_output=True, timeout=5)
                else:
                    try:
                        os.killpg(proc.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                proc.kill()
                proc.wait()
                status, reason = "blocked", "timeout"
            else:
                if code == 0:
                    status, reason = "passed", "completed"
                elif code in spec.get("blocked_codes", []):
                    status, reason = "blocked", "prerequisite_or_incomplete"
                else:
                    status, reason = "failed", "nonzero_exit"
    except (OSError, subprocess.SubprocessError):
        status, reason = "blocked", "cannot_run"
    return {"name": name, "status": status, "reason": reason, "code": code,
            "seconds": round(time.monotonic() - start, 3)}


def verify(root, cfg, profile, verbose=False, *, deadline=None):
    if profile not in cfg["profiles"]:
        raise ValueError("unknown check profile")
    selected = cfg["profiles"][profile]
    checks = []
    for name in selected:
        spec = cfg["checks"][name]
        if deadline is not None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                checks.append({"name": name, "status": "blocked", "reason": "deadline"})
                continue
            spec = {**spec, "timeout": min(spec["timeout"], remaining)}
        checks.append(run_check(root, name, spec, verbose))
    checks.extend({"name": name, "status": "not_run", "reason": "outside_profile"}
                  for name in cfg["checks"] if name not in selected)
    states = {item["status"] for item in checks}
    status, rc = ("blocked", 2) if "blocked" in states else (
        ("failed", 1) if "failed" in states else ("passed", 0))
    return {"schema_version": 1, "profile": profile, "status": status, "exit_code": rc, "checks": checks}


def snapshot(root):
    def git(*args):
        result = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=5)
        return result.stdout if result.returncode == 0 else None
    try:
        revision = git("rev-parse", "--verify", "HEAD")
        status = git("status", "--porcelain")
        return {"commit": revision.decode("ascii").strip() if revision else None,
                "dirty": bool(status) if status is not None else None}
    except (OSError, subprocess.TimeoutExpired):
        return {"commit": None, "dirty": None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="default")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--verbose", action="store_true", help="show checker output on stderr")
    parser.add_argument("--record", action="store_true", help="save evidence in .harness/runs")
    args = parser.parse_args()
    try:
        result = verify(ROOT, load(), args.profile, args.verbose)
        if args.record:
            result["revision"] = snapshot(ROOT)
            run_id = uuid4().hex
            dest = ROOT / ".harness" / "runs" / (run_id + ".json")
            dest.parent.mkdir(exist_ok=True, parents=True)
            result["evidence"] = dest.relative_to(ROOT).as_posix()
            tmp = dest.with_suffix(".tmp")
            tmp.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
            tmp.replace(dest)
    except (ValueError, OSError) as exc:
        print(str(exc), file=sys.stderr)
        result = {"schema_version": 1, "profile": args.profile, "status": "blocked", "exit_code": 2, "checks": []}
    if args.json:
        print(json.dumps(result))
    else:
        for check in result["checks"]:
            print(f"{check['name']}: {check['status']} ({check['reason']})")
        print(result["status"], result.get("evidence", ""))
    return result["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
