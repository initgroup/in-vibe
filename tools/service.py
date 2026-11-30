"""Manage the chapter 6 web app and its persistent workshop database."""
import argparse
import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "seminar"
URL = "http://127.0.0.1:8000"


def initialize(folder):
    target = folder / ".env"
    if target.exists():
        print("기존 .env를 사용합니다. 설정값은 유지됩니다.")
        return
    template = (folder / ".env.example").read_text(encoding="utf-8")
    for key in ("PGPASSWORD", "TEST_PGPASSWORD"):
        template = template.replace(f"\n{key}=\n", f"\n{key}={secrets.token_hex(32)}\n")
    # Publish a complete private file. Concurrent initializers cannot replace it.
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(template)
            tmp.close()
            try:
                os.link(temporary, target)
                print("examples/seminar/.env 생성 완료. 운영자 기능은 기본으로 꺼져 있습니다.")
            except FileExistsError:
                print("기존 .env를 사용합니다.")
        finally:
            temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "init", "start", "stop", "restart", "status", "logs"))
    action = parser.parse_args().action
    if action == "setup":
        folder = SAMPLE / ".venv"
        python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if not python.is_file():
            result = subprocess.run([sys.executable, "-m", "venv", str(folder)], check=False)
            if result.returncode:
                return result.returncode
        requirements = SAMPLE / "requirements-dev.txt"
        result = subprocess.run([str(python), "-m", "pip", "install", "-r", str(requirements)], check=False)
        if result.returncode == 0:
            print(f"개발용 가상환경 준비 완료. Python 경로는 {python} 입니다.")
        return result.returncode
    if action == "init":
        initialize(SAMPLE)
        return 0
    docker = shutil.which("docker")
    if not docker:
        print("Docker Desktop을 설치·실행하고 터미널을 다시 여세요 (Docker Compose v2 필요).", file=sys.stderr)
        return 2
    env_file = SAMPLE / ".env"
    if not env_file.is_file():
        if action not in {"start", "restart"}:
            print("로컬 설정이 없습니다. start 명령으로 서비스를 먼저 시작하세요.", file=sys.stderr)
            return 2
        initialize(SAMPLE)
    base = [docker, "compose", "-p", "in-vibe-workshop", "--env-file", str(env_file),
            "-f", str(SAMPLE / "compose.workshop.yaml")]
    # Use the workshop file even if the host has unrelated DB/application settings.
    env = {k: v for k, v in os.environ.items() if k.upper() not in {
        "PGDATABASE", "PGUSER", "PGPASSWORD", "SEMINAR_STAFF_KEY", "COMPOSE_PROFILES"}}

    def compose(*args):
        return subprocess.run([*base, *args], cwd=SAMPLE, env=env, check=False).returncode

    if action in {"stop", "restart"}:
        result = compose("stop", "web", "db")
        if result or action == "stop":
            return result
    if action in {"start", "restart"}:
        result = compose("up", "-d", "--build", "--wait", "web")
        if result == 0:
            print(f"브라우저에서 {URL} 을 여세요.")
        return result
    if action == "logs":
        return compose("logs", "--tail", "50", "web", "db")
    return compose("ps", "--all")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except OSError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2)
