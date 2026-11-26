# 인아이티 세미나 신청 웹 스타터

개발자와 업무 담당자가 ‘마지막 한 자리에 두 사람이 동시에 신청하면 한 명만 접수한다’는 규칙을 합의하고, Codex와 작은 변경을 구현하고 검증하는 예제다. 최초 화면부터 DB 마이그레이션, 실제 SQL, CSS·JS, 자동 검사까지 들어 있다.

**공유 저장소** [initgroup/in-vibe](https://github.com/initgroup/in-vibe)

## 첫 실행 전 읽을 네 문서

| 문서 | 담당하는 질문 |
| --- | --- |
| [README.md](README.md) | 어떤 문제를 풀며, 누가 어떤 명령으로 실행하는가? |
| [AGENTS.md](AGENTS.md) | AI가 어디까지 수정하고 무엇을 사람에게 물어야 하는가? |
| [DESIGN.md](DESIGN.md) | 화면, 업무 규칙, 데이터, 보안을 어떤 경계로 나눴는가? |
| [HARNESS.md](HARNESS.md) | 변경의 합격 조건, 검사 명령과 인수 증거는 무엇인가? |

## 1. 준비

Python 3.12, Git, VS Code, PostgreSQL을 준비한다. 이 예제의 기본 DB는 Docker Compose에서 시작하는 PostgreSQL 17이다. 이미 설치한 **개발용 PostgreSQL**을 사용할 때는 Compose를 생략하고 테이블·스키마를 생성할 수 있는 교육 전용 DB와 사용자 정보를 입력한다. 운영 DB를 연결하지 않는다. 기본 화면은 `http://127.0.0.1:8000`에서 연다.

아래 명령의 시작 위치는 압축을 해제한 뒤 `app`, `scripts`, `requirements-dev.txt`가 보이는 저장소 루트다.

**Windows PowerShell**

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
code .
```

**macOS 또는 Linux**

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
cp .env.example .env
code .
```

VS Code의 확장 탭에서 Microsoft의 Python과 Python Debugger, OpenAI의 Codex를 설치한다. 명령 팔레트의 **Python: Select Interpreter**에서 위에서 만든 `.venv`를 선택한 뒤 **새 터미널**을 연다. 앞으로 나오는 `python`은 이 환경의 실행 파일이다. Windows에서 터미널이 가상환경을 자동 활성화하지 않으면 각 `python`을 `.\.venv\Scripts\python.exe`로 바꿔 입력하면 된다. 첫 실행에서 `python -c "import sys; print(sys.executable)"`로 위치를 확인한다. 왼쪽 Codex 창을 열고 조직에서 승인한 계정·환경으로 로그인한다.

## 2. DB 준비와 환경 설정

`.env`의 빈 `PGPASSWORD`를 **이 실습에만 쓸 새 비밀번호**로 채운다. 공유 저장소에는 `.env.example`만 올린다. 호스트는 기본적으로 `127.0.0.1`, DB 이름은 `init_seminar`, 사용자는 `seminar`다. 로컬에서 다른 PostgreSQL이 5432 포트를 쓰고 있다면 Compose를 처음 시작하기 전에 `PGPORT=55432`처럼 비어 있는 포트로 바꾼다. 브라우저 접속 주소와 `APP_ORIGIN`은 일치시킨다. localhost와 127.0.0.1은 서로 다른 origin이다.

```sh
docker compose up -d --wait db
python -m scripts.migrate
python -m uvicorn app.main:app --reload
```

Docker가 없는 PC는 위의 첫 줄만 생략한다. `.env`를 기존 개발 DB의 host·port·database·user·password로 맞추고 마이그레이션부터 시작한다. 서버를 띄울 때 VS Code의 **실행 및 디버그 → 세미나 앱 · FastAPI**를 이용해도 된다. `--reload`는 로컬 수정 내용을 다시 읽는 개발 모드다. 서버 종료는 Ctrl+C, 실습 DB 일시 중지는 `docker compose stop db`다. 다음에 같은 볼륨으로 시작하면 신청 기록과 로그인 암호가 유지된다. 기존 볼륨의 DB 암호는 `.env`만 고쳐서 변경되지 않는다.

## 3. 사용자 화면에서 결과 확인

1. 브라우저에서 [세미나 목록](http://127.0.0.1:8000/)을 열고 **바이브코딩 실습 세미나**를 선택한다. 새 DB에는 정원 1명의 세미나가 하나 들어 있다.
2. 최초 상세 화면을 일반 창과 별도 시크릿 창에서 각각 연다. 두 창은 서로 다른 브라우저 참여자로 취급한다.
3. 한 창에서 **세미나 신청**을 누른다. POST가 끝나면 상세 화면으로 이동하며 ‘이 브라우저에서 신청을 완료했습니다’가 표시된다. 같은 참여자의 동일 POST가 다시 와도 신청 레코드는 하나다.
4. 다른 창의 오래된 화면에서 신청하면 서버가 마감 상태를 다시 확인하고 409 화면을 반환한다. **좌석 현황 새로고침**을 눌렀다면 남은 좌석이 0이 되고 신청 버튼이 비활성화된다.
5. JS를 끈 상태에서도 목록 → 상세 → 신청 → 결과의 기본 경로가 동작한다. 자동 검사는 HTTP 응답과 DB 결과를 확인한다. 실제 브라우저의 키보드 이동, 화면 폭, 피드백 가독성은 별도로 살핀다.

데모는 임의의 브라우저 쿠키로 재시도를 식별한다. 쿠키 삭제, 새 프로필, 새 기기를 동일인으로 판별할 수 없다. 실제 1인 1신청 서비스로 전환하려면 조직 인증의 사용자 ID로 키를 바꾸고 권한, 개인정보 보관 주기, 감사 기록과 계정 단위 중복 테스트를 설계한다. 변경 요청에는 숨은 폼 토큰, SameSite 쿠키, 전달된 Origin 검사를 적용한다. 교육용 서버는 기본 루프백 주소에서 사용한다.

## 4. 소스에서 이동할 위치

| 작업 | 첫 진입점 | 이 예제에서 확인할 일 |
| --- | --- | --- |
| 화면·라우트 | `app/main.py`, `app/templates/` | 목록/상세 렌더링, 신청·마감 응답, 접근성 라벨 |
| 화면 스타일·부분 갱신 | `app/static/app.css`, `app/static/seats.js` | CSS 레이아웃과 JS의 재조회·상태 변경을 분리 |
| 업무 규칙 | `app/domain.py` | 기존 신청 → 마감 → 신규 접수 순서 |
| DB 조회·쓰기 | `app/repository.py` | 동일 세미나 잠금, 잔여 좌석 재계산, 파라미터 바인딩 |
| 접속 설정·풀 | `app/config.py`, `app/db.py` | 프로세스별 풀 크기, 대기 제한, 연결 반납 |
| DB 변경 | `migrations/*.sql`, `scripts/migrate.py` | 마이그레이션 버전·체크섬, 재실행 가능 여부 |
| 실행과 인수 검사 | `scripts/check.py`, `tests/`, [CI 워크플로](../.github/workflows/ci.yml) | 업무·HTTP·계층 경계·실제 DB·동시성 |
| 개발 도구 | `.vscode/`, `.env.example`, `compose.yaml` | 디버그 실행, 작업 명령, 로컬 DB |

사이트의 화면 이동은 서버가 HTML을 렌더링하는 MPA다. 좌석 새로고침만 JSON API로 갱신한다. SPA 전환을 선택한다면 동일 API 계약을 유지하면서 클라이언트 라우팅, 뒤로가기·직접 진입, 상태 복구와 권한 처리를 별도 작업으로 설계한다. 분기 기준과 인수 예시는 DESIGN.md에 있다.

## 5. 트랜잭션·풀·스키마

앱 시작 시 프로세스마다 psycopg 연결 풀 하나를 열고 종료 시 닫는다. DB를 쓰는 동기 엔드포인트는 필요한 시간만 연결을 빌린다. `DB_POOL_MIN=1`, `DB_POOL_MAX=4`가 교육용 초기값이다. 기본 대기 시간 5초와 대기자 상한 20개, SQL 실행 제한 8초·잠금 대기 제한 5초를 적용했다. 실제 용량은 요청률·쿼리 시간·DB의 동시 연결 예산을 측정해 조정한다. 워커 3개에서 프로세스당 최대 4개면 웹 앱만 최대 12개다. 작업자, 배치, 배포 중 겹치는 이전/신규 인스턴스와 관리자의 여유 연결도 계산한다.

신청 트랜잭션은 해당 세미나 행을 `SELECT … FOR UPDATE`로 잠근다. 잠금을 얻은 다음 현재 신청 수와 해당 브라우저의 기존 신청을 다시 조회한다. 고유키 `(session_id, attendee_key)`가 같은 브라우저의 중복 저장을 막는다. 신청을 추가하는 다른 기능도 같은 잠금 규약을 사용해야 정원을 일관되게 지킬 수 있다. 연결 컨텍스트를 벗어날 때 커밋 또는 롤백 후 반납한다.

SQL은 번호 순서로 적용한다. 이미 적용한 파일은 체크섬으로 확인한다. 스키마를 바꿀 때는 기존 설치 SQL 대신 다음 번호 SQL을 추가하고, 데이터 전환·이전 코드 호환·복구 절차를 함께 검토한다. 자동 마이그레이션 명령은 하나의 트랜잭션으로 실행하기 때문에 트랜잭션 밖에서만 가능한 DDL 작업은 별도로 설계한다.

## 6. 변경 전후에 쓰는 실행형 하네스

```sh
python -m scripts.check
python -m scripts.check --db
```

첫 명령은 Ruff와 Python unittest를 실행한다. 기본 규칙과 HTTP 테스트는 메모리 대역으로 DB 없이 실행한다. 두 번째는 **현재 PG 설정**의 DB에 새 임시 스키마를 만들고 실제 PostgreSQL에서 마이그레이션을 두 번 적용한다. 두 참가자의 마지막 좌석 경쟁, 동일 참여자 재시도, 예외 롤백을 확인한 뒤 테스트가 만든 스키마만 삭제한다. `--db`는 반드시 개발·학습 전용 DB에서 실행한다. CI는 독립 PostgreSQL 서비스에서 같은 명령을 실행한다. GitHub에서 첫 push/PR 후 Actions의 `seminar-check / verify` 결과를 확인한다. 브랜치 보호를 쓰는 조직은 이 검사 이름을 필수 상태로 지정할 수 있다.

**VS Code에서 Codex에 보낼 첫 요청**

> README.md, AGENTS.md, DESIGN.md, HARNESS.md와 tests/test_postgres.py를 읽고 현재 신청 규칙을 네 줄로 정리해 줘. 이어서 세미나 목록을 ‘잔여석이 있는 과정 우선, 같은 상태에서는 기존 ID 순서’로 정렬해 줘. 재현 테스트가 변경 전에 실패하는지 확인하고, 정렬 외 동작과 마이그레이션을 유지해. 변경한 파일과 각 검사 명령·결과를 알려 줘.

검토자는 가장 가까운 테스트, 변경 사항 비교, 실행 화면 순서로 확인한다. 실패를 재현할 조건이나 기대값이 합의되지 않았을 때는 먼저 업무 담당자에게 결정할 질문을 남긴다. 첫 배포와 외부 공개, 실데이터 사용은 조직의 별도 검토 범위다.

## 7. 자주 만나는 시작 문제

| 증상 | 확인할 항목 |
| --- | --- |
| DB에 연결하지 못함 | `docker compose ps`, 앱과 DB의 호스트·포트·DB명·사용자, 신규 볼륨 생성 시 사용한 로컬 암호 |
| 세미나 테이블이 없음 | 앱과 동일한 `.env`, 동일한 가상환경에서 `python -m scripts.migrate` 실행 |
| 신청 시 403 | `APP_ORIGIN`과 브라우저 주소를 일치시킨 뒤 상세 페이지를 다시 열어 정상 쿠키·폼을 받기 |
| 마지막 좌석 테스트가 종료되지 않음 | 테스트 전용 DB의 권한, 스키마 생성 권한, 대기 연결 및 데이터베이스 로그 |
| 수정한 파일이 반영되지 않음 | VS Code에서 연 루트, 선택한 인터프리터, 실행 프로세스의 루트, 브라우저의 서버 주소 |
| 새 PC에서 실행 | 코드·설치 SQL·.env.example만 가져온 뒤 새 로컬 비밀번호로 1~3단계 실행 |

## 참고 자료

- [OpenAI Codex IDE](https://developers.openai.com/codex/ide/)와 [AGENTS.md 적용 안내](https://developers.openai.com/codex/guides/agents-md/)
- [VS Code Python 환경](https://code.visualstudio.com/docs/python/environments)
- [FastAPI 애플리케이션 lifespan](https://fastapi.tiangolo.com/advanced/events/)
- [Psycopg 연결 풀](https://www.psycopg.org/psycopg3/docs/advanced/pool.html)과 [PostgreSQL 행 잠금](https://www.postgresql.org/docs/current/explicit-locking.html)
