# HTTP 계약

이 서비스의 기본 화면은 MPA이며 JavaScript는 잔여석 JSON을 조회한다. 참가자 식별 쿠키는 상세 페이지를 열 때 정하고, 변경 폼은 화면이 발급한 CSRF 값으로 검증한다.

| 메서드·경로 | 정상 결과 | 거부·예외 |
| --- | --- | --- |
| `GET /` | 세미나 목록 HTML 200 | — |
| `GET /sessions/{id}` | 상세 HTML 200, 브라우저 식별·CSRF 쿠키 | 미존재 404 |
| `POST /sessions/{id}/book` | 신규·동일 참가자 재시도 모두 상세로 303 | 유효한 요청에서 정원 도달·수동 마감 409, 미존재 404, 위조 방지 검사 실패 403 |
| `GET /api/sessions/{id}` | 200. `id`, `capacity`, `remaining`, `registration_open` JSON | 미존재 404 |
| `GET /staff` | 담당자 인증 후 마감 화면 200 | 기능 꺼짐 404, 자격 없음 401 |
| `POST /staff/sessions/{id}/close` | 담당자 인증·CSRF 확인 후 `/staff`로 303. 이미 마감한 세미나도 같은 결과 | 기능 꺼짐·대상 미존재 404, 자격 없음 401, CSRF 거부 403 |

`id`는 양의 정수이며 FastAPI는 유효하지 않은 경로 값과 형식에 맞지 않는 폼을 422로 거부한다. DB 연결 오류 처리 경로는 503과 `Retry-After`를 반환한다. 민감한 요청 헤더·폼 값이나 DB 예외 원문은 응답에 포함하지 않는다.

운영자 API 접근 권한은 [보안 계약](SECURITY.md), 접수·중복·동시성 의미는 [업무 인수 조건](REQUIREMENTS.md)을 따른다. 현재 구현과 요청별 테스트는 [main.py](../src/main.py) · [test_web.py](../tests/test_web.py)에 있다.
