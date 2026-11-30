# 인아이티 바이브코딩 하네스 실습

**마지막 한 자리에 두 사람이 동시에 신청하면, 누가 접수됐는지 어떻게 확인할까요?** 이 저장소에는 세미나 신청 웹 앱과 그 결과를 독립적으로 확인하는 검사 프로그램이 함께 들어 있습니다. Codex는 서비스 코드를 수정하고, Python은 합의한 규칙으로 결과를 검사합니다. 같은 검사를 터미널, Codex 종료 훅, GitHub Actions에서 호출합니다.

[저장소 복제·확장 설치·서비스 시작과 중지](../../docs/SEMINAR_QUICKSTART.md)에서는 저장소 루트에서 `python tools/service.py start` 한 줄로 로컬 설정을 준비하고 웹과 DB를 함께 실행한다. 아래 개별 Python 개발 환경은 앱을 직접 수정하고 DB 통합 검사를 실행할 때 사용한다.

## 첫 실습 · 일부러 실패시키고 같은 입력으로 다시 검사하기

Git과 Python 3.12를 준비하고 이 예제 폴더에서 아래 명령을 실행하세요. 이 실습은 Python 표준 라이브러리만 사용하며 원본 소스와 DB를 건드리지 않습니다.

```sh
git clone -b seminar-v77 https://github.com/initgroup/in-vibe.git
cd in-vibe/examples/seminar
python -B harness/verify_drill.py
```

실습의 입력은 **접수 마감, 잔여 1석**입니다. 잔여석만 보고 신청을 허용한 임시 코드에서 `before_exit: 1`, 마감 상태도 확인하도록 고친 뒤 `after_exit: 0`이 나옵니다. 두 값이 같은 입력에서 나왔는지 확인하세요. 이 명령을 실행하는 데 Codex 로그인이나 전용 하네스 설치 프로그램은 필요하지 않습니다.

## 처음 여는 순서

| 지금 알고 싶은 것 | 바로 열 위치 |
| --- | --- |
| Codex에 무엇을 맡기고 언제 사람에게 돌려보내나? | [프로젝트 지침](AGENTS.md) |
| 기능을 고칠 때 화면에서 DB까지 어떤 경로를 따라가나? | [ARCHITECTURE.md](ARCHITECTURE.md) · [서비스 소스](src/) |
| 누가 검사를 시작하고 실패 후 무엇이 다시 실행되나? | [실행 절차](docs/HARNESS.md) · [통합 검사](harness/validate.py) · [프로젝트 보안 검사](harness/security.py) |
| 업무 규칙을 어떤 결과와 비교하나? | [업무 인수 조건](docs/REQUIREMENTS.md) · [회귀 테스트](tests/) |
| 마감 사례의 테스트와 종료 훅은 어떻게 실행하나? | [장표별 실습 안내](docs/HARNESS.md) |

## 웹 앱과 실제 검사를 실행하기

아래 PowerShell 명령은 **이 예제 폴더** 기준입니다. `python --version`이 3.12인지 확인하세요. Windows에서 `py -3.12`로 실행 중이면 첫 줄의 `python`을 그 명령으로 바꿀 수 있습니다.

```powershell
py -3.12 ../../tools/service.py setup
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe harness/validate.py
```

이미 개인 `.env`가 있으면 복사 단계를 생략하세요. macOS·Linux에서는 `python3.12 ../../tools/service.py setup`으로 준비하고 `source .venv/bin/activate`와 `cp .env.example .env`를 실행합니다. 아래의 `python`은 이 가상환경의 Python을 뜻합니다. VS Code에서 루트를 열고 **Python: Select Interpreter**로 `.venv`를 선택한 뒤 새 터미널을 여세요. PowerShell에서는 가상환경을 활성화하지 않아도 위와 같이 Python 경로를 직접 사용할 수 있습니다.

1. 개인 `.env`에 개발용 `PGPASSWORD`와 시험용 `TEST_PGPASSWORD`를 서로 다른 값으로 설정합니다. 운영자 마감 실습까지 하려면 `SEMINAR_STAFF_KEY`에 `python -c "import secrets; print(secrets.token_hex(32))"`으로 만든 값도 넣습니다. 각 값은 이 PC에만 둡니다.
2. Docker Compose를 쓴다면 다음 명령으로 개발용 PostgreSQL을 준비합니다. 별도로 준비한 개발용 DB를 사용할 때는 첫 줄을 생략하고 접속 설정을 맞춥니다.

```sh
docker compose up -d --wait db
python -m scripts.migrate
python -m uvicorn src.main:app --reload
```

3. [세미나 목록](http://127.0.0.1:8000/)에서 한 자리를 남긴 과정을 엽니다. 서로 다른 브라우저 프로필에서 각각 신청하고, 성공한 참가자가 같은 요청을 다시 보냈을 때도 DB 신규 행이 한 건인지 확인합니다. [운영자 화면](http://127.0.0.1:8000/staff)의 로컬 실습 계정명은 `staff`이며 암호는 `SEMINAR_STAFF_KEY`입니다.
4. 다른 터미널에서 **시험 전용 DB**를 시작해 동시성까지 검사합니다. 개발용 DB는 사용자의 연습 기록을 보관하고, 시험용 DB는 각 시험에 분리된 스키마를 사용합니다.

```sh
docker compose up -d --wait db-test
python harness/validate.py --db --json
```

`--db`를 생략하면 실제 DB 단계는 `not_run`으로 표시됩니다. 웹 서버는 Ctrl+C로 종료하고 DB는 `docker compose stop db db-test`로 멈춥니다. 구버전 예제 사용자는 루트의 새 `.env`로 개인 설정을 옮기고 기존 개발 DB에 `python -m scripts.migrate`를 실행합니다.

## VS Code에서 첫 변경 맡기기

이 예제 폴더를 열어 [Stop 훅 설정](.codex/hooks.json)과 [실행 코드](harness/codex_stop.py)를 먼저 확인하세요. 프로젝트 훅을 지원하는 Codex에서 설정을 신뢰한 뒤, **같은 Codex 탭**에 다음처럼 요청해 보세요.

> 세미나 목록에서 지금 신청할 수 있는 과정을 위에 모아 줘. 같은 그룹 안에서는 기존 ID 순서를 지켜. 좌석이 남아도 운영자가 마감한 과정은 아래 그룹이야. 변경 전 실패하는 순서 예시를 만들고, 수정 후 같은 예시로 다시 검사해 줘. 확인한 테스트 이름과 결과를 알려 줘.

[실습 안내](docs/HARNESS.md)의 경로를 따라 개발자의 명령, Codex 종료 이벤트, CI가 같은 검사를 어떻게 재사용하는지 비교하면 됩니다.
