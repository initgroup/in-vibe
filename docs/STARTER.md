# 새 프로젝트 시작하기

Python 3.12 이상으로 저장소 루트에서 실행한다. 기본 예제와 공통 도구는 표준 라이브러리만 사용한다.

```sh
python -B harness/context.py --task plan
python -B harness/validate.py --profile ci --verbose --record
```

첫 명령은 현재 저장소의 지침과 설계 근거를 읽어 새 대화에 붙일 입력을 출력한다. 기본 예제는 입력 순서와 대소문자를 유지해 중복 행을 없앤다. UTF-8 줄 목록을 `python -m src.lines`의 표준 입력으로 주면 결과가 출력된다. 두 번째 명령은 맥락 파일, 회귀 테스트, 실제 CLI를 각각 확인한다.

## 첫 기능을 자기 업무로 바꾸기

1. [업무 계약](CONTRACT.md)에 실제 사용자, 입력, 정상·경계·거부 기대값과 근거를 적는다. 이 문서는 `docs/CONTRACT.md`에 있다. `tests/cases.json`의 예시 정답을 함께 교체한다.
2. `src/lines.py`와 `tests/test_acceptance.py`를 실제 업무 코드와 독립 테스트로 교체한다. `scripts/smoke.py`가 실제 API·CLI·배치·화면 중 해당 진입점을 통과하도록 바꾼다. 필요한 경우 CI에 서비스와 의존성 설치를 추가한다.
3. `project.toml`의 이름, 작업 문서, 프로필과 명령을 맞춘다. 예를 들어 Node 프로젝트라면 CI에 Node와 `npm ci`를 준비하고 `argv = ["node", "--test"]`를 필수 검사로 지정할 수 있다. 기본 검사의 `--require` 값도 실제 인수 테스트 모듈에 맞춘다. 하네스 실행기는 Python을 사용하며 제품의 언어는 별도로 정한다.
4. 같은 입력을 결함 버전과 수정 버전에서 실행한다. `--verbose`로 실패 증거를 보고, `--record`로 검사 범위와 결과를 남긴다. [인계 양식](HANDOFF.md)에 다음 담당자가 재실행할 명령과 남은 결정을 적는다.

[개발 여정](WORKFLOW.md) · [운영 검증](OPERATIONS.md) · [설계 결정](DECISIONS.md)

새 사본에는 기존 Git 이력과 원격 주소가 없다. 이 폴더를 독립 저장소로 쓰려면 내용을 검토하고 `git init` 후 팀의 원격을 연결한다. Git 훅을 사용할 경우 Windows에서 처음 커밋할 때 `git add --chmod=+x .githooks/pre-commit`으로 실행 비트를 기록할 수 있다.
