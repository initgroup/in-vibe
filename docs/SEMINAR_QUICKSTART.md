# 6장 · 저장소를 받아 첫 검증과 웹 서비스 실행하기

이 장은 Python 하네스와 Docker 기반 세미나 신청 실습을 다룹니다. 설치 없이 첫 화면을 실행하려면 [루트 README](../README.md)의 빠른 시작을 이용하세요.

이미 저장소를 받은 Windows 사용자는 Python 3.12 설치 후 아래 명령을 실행할 수 있습니다.

| 작업 | 저장소 루트에서 실행할 명령 |
| --- | --- |
| 하네스 실습 | `.\scripts\start-harness.cmd` |
| Docker 세미나 서비스 시작 | `.\scripts\start-web.cmd` |
| Docker 세미나 서비스 중지 | `.\scripts\stop.cmd` |
| Docker 세미나 서비스 재시작 | `.\scripts\restart.cmd` |
| 세미나 앱 개발용 Python 가상환경 준비 | `.\scripts\setup-python.cmd` |

`.\scripts\setup-python.cmd`는 기존 가상환경을 재사용하고 `requirements-dev.txt`에 따라 앱·테스트 패키지를 설치합니다. 가상환경을 활성화하지 않고도 `.\examples\seminar\.venv\Scripts\python.exe`로 실행할 수 있습니다.

Docker 세미나 서비스는 Docker Desktop을 먼저 실행한 뒤 [8000번 포트](http://127.0.0.1:8000/)에서 확인할 수 있습니다.

## 준비와 복제

Windows에서 Git for Windows, Python 3.12 이상, Visual Studio Code를 설치한다. 설치 직후 새 터미널에서 `git --version`, `python --version`으로 확인한다. 아래의 `python`이 실행되지 않고 Python Launcher를 설치했다면 각 명령의 `python`을 `py -3.12`로 바꾼다. 웹 실습에는 Linux 컨테이너를 사용하는 Docker Desktop과 Compose v2의 `--wait` 지원이 필요하다. 첫 웹 실행에는 이미지와 Python 패키지를 받을 인터넷 연결이 필요하다.

이 발표 PC는 기본 `python`이 Anaconda 3.6이고 별도로 Python 3.12가 설치되어 있다. 이 경우 새 PowerShell에서 아래처럼 **현재 터미널에서만** 설치 경로를 우선시한다. 다른 PC는 실제 3.12 이상 설치 경로를 사용한다.

```powershell
$env:Path = "$env:LOCALAPPDATA\Programs\Python\Python312;$env:Path"
python --version
```

- **VS Code**에서 Ctrl+Shift+P → **Git: Clone** → `https://github.com/initgroup/in-vibe.git` → 저장할 상위 폴더 선택 → **열기**. 터미널 메뉴에서 새 터미널을 열고 `git switch seminar-v77`을 실행한다. 공개 시점 이후 원격에 있는 강의용 브랜치를 선택하는 순서다.
- **Visual Studio**에서는 시작 화면의 **리포지토리 복제** 또는 **Git → 리포지토리 복제**에서 같은 주소를 입력한다. Git 브랜치 목록에서 `origin/seminar-v77`을 체크아웃하거나 복제한 폴더의 터미널에서 `git switch seminar-v77`을 실행한다.
- **코딩 에이전트**를 사용할 때는 VS Code 확장(Ctrl+Shift+X)에서 **Codex**(게시자 OpenAI, ID `openai.chatgpt`) 또는 **Claude Code**(게시자 Anthropic, ID `anthropic.claude-code`)를 설치한다. 해당 패널을 열어 본인의 계정으로 인증한다. Python 하네스 실습에는 로그인할 필요가 없다.
- 공식 안내는 [VS Code 설치](https://code.visualstudio.com/download), [VS Code의 Git](https://code.visualstudio.com/docs/sourcecontrol/quickstart), [Visual Studio에서 복제](https://learn.microsoft.com/visualstudio/version-control/git-clone-repository-from-url), [Codex](https://developers.openai.com/codex/ide/), [Claude Code](https://code.claude.com/docs/en/vs-code), [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/)에서 확인한다.

터미널로 바로 받으려면 GitHub에 강의 브랜치가 게시된 뒤 아래를 실행한다.

```powershell
git clone -b seminar-v77 https://github.com/initgroup/in-vibe.git in-vibe
cd in-vibe
git branch --show-current
```

오프라인 또는 원격 게시 전에는 배포받은 `in-vibe-seminar-v77.bundle`이 있는 폴더에서 아래를 실행한다. VS Code의 **파일 → 폴더 열기**에서 새로 생긴 `in-vibe`를 연다. 원격 방식과 번들 방식 중 하나만 실행한다.

```powershell
git clone -b seminar-v77 ./in-vibe-seminar-v77.bundle in-vibe
cd in-vibe
git branch --show-current
```

두 방법 모두 출력이 `seminar-v77`이고 현재 폴더에 `project.toml`이 있는지 확인한다. 나머지 명령은 이 저장소 루트 기준이다.

## 터미널에서 첫 요청을 검증하기

```powershell
python -B harness/verify_drill.py
python -B harness/context.py --task fix
python -B harness/validate.py --profile ci --verbose --record
```

1. 첫 명령은 접수가 끝났는데 한 자리가 남은 사례를 임시 사본에서 재현한다. 같은 입력에서 `before_exit = 1`, `after_exit = 0`이면 잘못된 동작과 수정된 동작을 구별했다.
2. 둘째 명령은 수정 요청에 필요한 지침·계약·인계 문서를 모은다. 에이전트에 전달할 때 실제 입력, 기대 결과와 관찰 결과를 채운다.
3. 마지막 명령에서 context, tests, cli-smoke가 통과하고 종료 코드가 0인지 본다. 이 검사는 공통 템플릿의 CLI를 실행한다. 아래 웹 앱은 별도로 시작한다.

## 브라우저에서 세미나 서비스를 실행하기

Docker Desktop을 켜고 엔진이 준비되면 다음을 실행한다.

```powershell
python tools/service.py start
```

`start`는 첫 실행에 로컬 DB 암호를 생성해 `examples/seminar/.env`에 보관한다. Docker로 PostgreSQL을 준비하고 앱 라이브러리를 설치한 뒤, 스키마·예제 회차를 적용하고 FastAPI 웹을 시작한다. 기존 `.env`는 보존하므로 템플릿을 수동으로 복사했고 `PGPASSWORD`가 비어 있으면 로컬용 값을 채운다. DB 초기화가 끝난 뒤에는 같은 암호를 사용한다. 운영자 화면은 기본 설정에서 비활성이다.

준비 상태가 확인되면 [홈](http://127.0.0.1:8000/)에서 회차를 열고 잔여석을 확인한다. [첫 회차 API](http://127.0.0.1:8000/api/sessions/1)에서도 회차 정보를 확인할 수 있다.

| 작업 | 저장소 루트에서 실행할 명령 | 확인할 결과 |
| --- | --- | --- |
| 상태 | `python tools/service.py status` | web과 db가 실행 중이고 healthy |
| 로그 | `python tools/service.py logs` | 웹과 DB의 최근 로그 50줄씩 |
| 중지 | `python tools/service.py stop` | 두 컨테이너가 멈추고 DB 볼륨은 유지 |
| 재시작 | `python tools/service.py restart` | 두 서비스를 다시 시작하고 홈이 응답 |
| 다음 날 시작 | `python tools/service.py start` | 기존 데이터로 재개 |

Docker 연결 오류는 Docker Desktop의 엔진 상태를 확인한다. 8000번 포트 사용 중 오류는 기존 개발 서버를 확인하고 해당 서버를 종료한 뒤 다시 시작한다. 이미지·패키지 다운로드 오류는 네트워크 복구 후 `start`를 재실행한다. 하네스의 세 명령은 Git 번들 및 Python만 있으면 오프라인에서도 실행할 수 있다.

## 내 업무로 시작하기

```powershell
python tools/new_project.py ../my-project
cd ../my-project
python -B harness/validate.py --profile ci --verbose --record
```

새 폴더에서 `docs/CONTRACT.md`에 입력·기대값을 적고 `tests/cases.json`과 `src/`를 업무에 맞춘다. `prompts/plan.md`를 열어 다음과 같이 첫 요청을 작성한다. “계약의 정상 입력과 경계 입력을 읽고, 변경할 파일과 통과 기준을 먼저 제안해 줘.” 이 폴더에는 공통 도구가 복사되며 웹 실습은 원래 저장소에서 운영한다.

## Git에 공유할 범위

강의 브랜치 `seminar-v77`에는 루트 README·AGENTS·ARCHITECTURE·project.toml, prompts·docs·harness·src·tests·scripts·tools, 공유 개발 설정과 훅, CI, 세미나 앱 소스·SQL 마이그레이션·컨테이너 정의·빈 `.env.example`를 포함한다. 교육 PPT·참고 원본, 로컬 `.env`, DB 데이터, 가상환경, 캐시, 개인 로그·검사 실행 결과는 제외한다. 담당자는 반영 전에 `git status --short`와 `git diff --cached --name-only`로 실제 파일 목록을 확인한다.
