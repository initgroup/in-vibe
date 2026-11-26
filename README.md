# 인아이티 바이브코딩 실습 자료

Python·PostgreSQL 웹 앱으로 바이브코딩을 시작하고, 팀이 같은 기준으로 변경을 검증하는 실습 자료입니다. 세미나 신청 앱에서 마지막 한 자리에 두 사람이 동시에 신청해도 한 건만 저장되는지 확인합니다.

| 폴더 | 내용 |
| --- | --- |
| [01_Source](01_Source/) | VS Code와 Codex로 수정할 수 있는 Python 웹 앱, PostgreSQL 마이그레이션, 테스트 |
| [02_Documents](02_Documents/) | 세미나 발표자료, 엔지니어링 장표 제작 가이드, 웹디자인 가이드, v1 전체 소스 열람본 |
| [03_Reference](03_Reference/) | 프롬프트·컨텍스트·하네스 엔지니어링, 반복 오류 예방에 관한 원문 |

## 시작하기

1. VS Code에서 `01_Source`를 엽니다. [실행 가이드](01_Source/README.md)에 따라 Python 가상환경과 PostgreSQL을 준비합니다.
2. [설계](01_Source/DESIGN.md)에서 화면·API·데이터의 책임을 읽고, [작업 지침](01_Source/AGENTS.md)에서 수정 범위를 확인합니다.
3. [검증 절차](01_Source/HARNESS.md)의 `python -m scripts.check`를 실행합니다. 실습용 PostgreSQL이 준비되면 `python -m scripts.check --db`로 중복 신청과 동시 요청을 검사합니다.

## 변경 자료를 함께 관리하기

코드나 DB를 바꿀 때는 `01_Source`의 구현과 해당 테스트부터 고칩니다. 실행 방법과 설계가 달라지면 관련 문서도 같은 변경에 반영합니다. `02_Documents`의 `Full_Source_v1.md`는 최초 배포용 스냅샷입니다. 현재 구현은 `01_Source`에서 확인할 수 있습니다.

GitHub Actions는 저장소 루트의 [CI 워크플로](.github/workflows/ci.yml)에서 `01_Source`를 작업 폴더로 사용합니다.
