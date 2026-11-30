# 인아이티 바이브 코딩 입문 템플릿

## 오목 게임 실행

Git이 설치된 Windows에서 PowerShell을 열고 실행하세요.

```powershell
git clone https://github.com/initgroup/in-vibe.git
cd in-vibe
.\start.cmd
```

기본 브라우저에서 [오목 게임](http://127.0.0.1:8080/)이 열립니다. Windows 기본 PowerShell로 실행되므로 Python, Docker Desktop, 패키지 설치 없이 시작할 수 있습니다.

**컴퓨터 대전**이나 **2인 대전**을 선택하세요. 15×15 판에서 흑돌이 먼저 두고, 가로·세로·대각선 중 한 방향에 돌 5개 이상을 이으면 이깁니다. 두었던 수는 무를 수 있고, 새 판에서 다시 시작할 수 있습니다. 대전 결과는 모드별로 이 브라우저에 저장됩니다.

코드를 바꿔 보고 싶다면 `web/index.html`에서 화면 구조, `web/styles.css`에서 디자인, `web/game.js`에서 게임 화면의 동작, `web/gomoku.js`에서 승리 판정과 컴퓨터 수 선택을 살펴보세요.

종료하려면 실행 창에서 **Ctrl+C**를 누르세요. 다른 터미널에서는 `.\stop.cmd`로 중지하고 `.\restart.cmd`로 다시 시작할 수 있습니다.

## 다음 실습

| 실습 | 준비와 실행 |
| --- | --- |
| 하네스 엔지니어링 | Python 3.12를 설치하고 `.\scripts\start-harness.cmd` 실행. 실패 재현과 자동 검사를 체험합니다. |
| Docker 웹·DB | Python 3.12와 Docker Desktop을 설치하고 Docker Desktop을 켠 뒤 `.\scripts\start-web.cmd` 실행. FastAPI와 PostgreSQL을 사용합니다. |
| 세미나 앱 로컬 개발 | Python 3.12 설치 후 `.\scripts\setup-python.cmd` 실행. `examples/seminar/.venv`를 만들고 앱·테스트 패키지를 설치합니다. |

가상환경은 세미나 앱을 로컬에서 개발하거나 테스트할 때 사용합니다. 입문 웹, 공통 하네스, Docker 실행에는 로컬 가상환경이 필요 없습니다.

실습 소스는 `harness/`와 `examples/seminar/`에 들어 있습니다. 자세한 실행 절차와 서비스 중지·재시작은 [심화 실습 안내](docs/SEMINAR_QUICKSTART.md)를 참고하세요. 독립 하네스 프로젝트는 [새 프로젝트 안내](docs/STARTER.md)에서 시작할 수 있습니다.

변경한 템플릿을 게시하려면 [GitHub 게시 명령](docs/PUBLISH.md)을 참고하세요.
