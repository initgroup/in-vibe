# 서비스 코드가 검사를 통과하는 경로

세미나 신청에는 **사용자의 업무 요청 경로**와 **그 변경을 검증하는 경로**가 있다. 업무 상태는 PostgreSQL이 보관하고, 검사 증거는 테스트 결과·컨트롤러 상태·CI 기록에 남는다.

## 화면에서 DB까지

| 시작점 | 다음 호출 | 책임 |
| --- | --- | --- |
| [템플릿](src/templates/)과 [정적 자원](src/static/) | [HTTP 진입점](src/main.py) | 서버가 렌더링한 목록·상세·신청 결과를 표시한다. 기본 탐색·신청은 HTML 링크·폼으로 진행하며, JS는 잔여석 갱신에 사용한다. |
| [HTTP 진입점](src/main.py) | [저장소](src/repository.py) | 요청 형태·쿠키·운영자 자격을 확인하고 결과를 303·409 등의 응답으로 바꾼다. |
| [저장소](src/repository.py) | [업무 규칙](src/domain.py)과 PostgreSQL | 동일 세미나 행을 잠근 뒤 현재 신청·잔여석·마감 상태로 저장 여부를 결정한다. |
| [DB 연결](src/db.py)·[설정](src/config.py) | PostgreSQL | 애플리케이션 시작과 종료에 풀을 열고 닫는다. 요청별 연결은 사용 후 반납한다. |
| [마이그레이션](scripts/migrate.py) | [번호가 붙은 SQL](migrations/) | DB 이력을 확인하고 적용되지 않은 SQL만 한 트랜잭션으로 실행한다. |

화면 설계는 서버가 페이지를 렌더링하는 MPA를 기본으로 한다. 잔여석 API를 이용한 부분 갱신은 페이지 안의 개선이다. SPA로 확장할 때는 브라우저의 상태 표시와 서버의 최종 신청 판정을 분리하고 같은 인수 조건을 유지한다. [업무·화면 계약](docs/REQUIREMENTS.md) · [HTTP 계약](docs/API.md) · [DB 계약](docs/DATABASE.md)

## 코드 변경에서 증거까지

| 위치 | 입력과 출력 |
| --- | --- |
| [AGENTS.md](AGENTS.md) · [docs/](docs/) | 개발자 목표와 서비스 계약을 Codex에 제공한다. 규칙마다 확인할 코드·테스트를 찾을 수 있다. |
| [harness/validate.py](harness/validate.py) · [harness/security.py](harness/security.py) · [tests/](tests/) | 현재 소스를 정책·품질·회귀 검사에 넣고 단계별 판정과 종료 코드를 낸다. |
| [.codex/hooks.json](.codex/hooks.json) · [종료 훅](harness/codex_stop.py) | Codex 런타임의 Stop 이벤트를 받는다. 실패 이유를 돌려주거나, 실패가 반복되면 사람에게 이관한다. |
| [독립 컨트롤러](harness/controller.py) | 자체 프로세스가 검사→조건부 수리→재검사 순서를 관리한다. 실행 상태를 로컬 파일에 기록한다. |
| [로컬 Git 훅](.githooks/pre-commit) · [CI](.github/workflows/ci.yml) | 선택적 커밋 전 검사와 서버의 격리된 재검사를 맡는다. 병합 보호는 저장소의 필수 검사 정책으로 설정한다. |

도메인 레이어는 웹 프레임워크와 DB 드라이버를 직접 불러오지 않는다. SQL은 저장소 계층에서 실행한다. 변경 경로가 이 경계를 넘으면 해당 규칙 테스트부터 확인한다. 인증·자료 공개 범위는 [보안 계약](docs/SECURITY.md), 실행 이벤트와 승인 시점은 [하네스 운영 절차](docs/HARNESS.md)에 둔다.
