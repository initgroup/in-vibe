import asyncio
import secrets
from contextlib import asynccontextmanager
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import Depends, FastAPI, Form, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from psycopg import OperationalError

from src.config import ROOT, Settings
from src.db import make_pool
from src.domain import BookingResult
from src.repository import Repository

templates = Jinja2Templates(directory=ROOT / "src/templates")
basic = HTTPBasic(auto_error=False)
SessionId = Annotated[int, Path(gt=0, le=2**63 - 1)]
FormToken = Annotated[str, Form(min_length=20, max_length=128)]


def require_staff(request: Request, credentials: Annotated[HTTPBasicCredentials | None, Depends(basic)]):
    staff_key = request.app.state.config.staff_key
    if not staff_key:
        raise HTTPException(404, "운영자 기능을 사용하지 않는 환경입니다.")
    if credentials:
        user_ok = secrets.compare_digest(credentials.username.encode(), b"staff")
        key_ok = secrets.compare_digest(credentials.password.encode(), staff_key.encode())
        if user_ok and key_ok:
            return
    raise HTTPException(
        401,
        "운영자 계정으로 로그인하세요.",
        headers={"WWW-Authenticate": 'Basic realm="seminar-staff"', "Cache-Control": "no-store"},
    )


def set_cookie(response, request, key, value):
    secure = urlsplit(request.app.state.config.origin).scheme == "https"
    response.set_cookie(key, value, httponly=True, samesite="strict", secure=secure, path="/")


def check_form(request, field, cookie_name):
    origin = request.headers.get("origin")
    expected = request.cookies.get(cookie_name, "")
    if origin is not None and origin != request.app.state.config.origin:
        raise HTTPException(403, "원래 신청 화면에서 다시 시도하세요.")
    if not expected or not secrets.compare_digest(expected.encode(), field.encode()):
        raise HTTPException(403, "화면을 새로고침하고 다시 시도하세요.")


def browser_key(request: Request):
    try:
        return UUID(request.cookies.get("seminar_browser", ""))
    except ValueError:
        return None


def create_app(settings=None, repository=None):
    @asynccontextmanager
    async def lifespan(app):
        config = settings or Settings.load()
        app.state.config = config
        if repository is not None:
            app.state.repo = repository
            yield
            return
        pool = make_pool(config)
        try:
            await asyncio.to_thread(pool.open, wait=True, timeout=10)
            app.state.repo = Repository(pool)
            yield
        finally:
            await asyncio.to_thread(pool.close)

    app = FastAPI(title="세미나 신청", lifespan=lifespan)
    app.mount("/static", StaticFiles(directory=ROOT / "src/static"), name="static")

    @app.exception_handler(OperationalError)
    async def unavailable(request, exc):
        return JSONResponse(
            {"detail": "데이터베이스가 응답하지 않습니다. 잠시 후 다시 시도하세요."},
            status_code=503,
            headers={"Retry-After": "5"},
        )

    @app.get("/", response_class=HTMLResponse)
    def list_page(request: Request):
        seminars = request.app.state.repo.list_sessions()
        return templates.TemplateResponse(request, "index.html", {"seminars": seminars})

    @app.get("/sessions/{session_id}", response_class=HTMLResponse)
    def detail_page(request: Request, session_id: SessionId):
        repo = request.app.state.repo
        seminar = repo.get(session_id)
        if not seminar:
            raise HTTPException(404, "세미나를 찾을 수 없습니다.")
        attendee = browser_key(request) or uuid4()
        csrf = request.cookies.get("seminar_csrf") or secrets.token_urlsafe(32)
        response = templates.TemplateResponse(
            request,
            "detail.html",
            {
                "seminar": seminar,
                "booked": repo.is_booked(session_id, attendee),
                "csrf": csrf,
            },
            headers={"Cache-Control": "no-store"},
        )
        for key, value in (("seminar_browser", str(attendee)), ("seminar_csrf", csrf)):
            set_cookie(response, request, key, value)
        return response

    @app.post("/sessions/{session_id}/book", response_class=HTMLResponse)
    def book(
        request: Request,
        session_id: SessionId,
        csrf: FormToken,
    ):
        check_form(request, csrf, "seminar_csrf")
        attendee = browser_key(request)
        if not attendee:
            raise HTTPException(403, "원래 신청 화면에서 다시 시도하세요.")
        outcome = request.app.state.repo.book(session_id, attendee)
        if outcome == BookingResult.NOT_FOUND:
            raise HTTPException(404, "세미나를 찾을 수 없습니다.")
        if outcome in (BookingResult.CLOSED, BookingResult.FULL):
            return templates.TemplateResponse(
                request, "full.html", {"session_id": session_id, "closed": outcome == BookingResult.CLOSED},
                status_code=409, headers={"Cache-Control": "no-store"},
            )
        return RedirectResponse(f"/sessions/{session_id}", status_code=303)

    @app.get("/api/sessions/{session_id}")
    def availability(request: Request, session_id: SessionId):
        seminar = request.app.state.repo.get(session_id)
        if not seminar:
            raise HTTPException(404, "세미나를 찾을 수 없습니다.")
        return JSONResponse(
            {"id": seminar.id, "capacity": seminar.capacity, "remaining": seminar.remaining,
             "registration_open": seminar.registration_open},
            headers={"Cache-Control": "no-store"},
        )

    @app.get("/staff", response_class=HTMLResponse, dependencies=[Depends(require_staff)])
    def staff_page(request: Request):
        csrf = request.cookies.get("seminar_staff_csrf") or secrets.token_urlsafe(32)
        response = templates.TemplateResponse(
            request, "staff.html", {"seminars": request.app.state.repo.list_sessions(), "csrf": csrf},
            headers={"Cache-Control": "no-store"},
        )
        set_cookie(response, request, "seminar_staff_csrf", csrf)
        return response

    @app.post("/staff/sessions/{session_id}/close", dependencies=[Depends(require_staff)])
    def close(request: Request, session_id: SessionId, csrf: FormToken):
        check_form(request, csrf, "seminar_staff_csrf")
        if not request.app.state.repo.close_registration(session_id):
            raise HTTPException(404, "세미나를 찾을 수 없습니다.")
        return RedirectResponse("/staff", status_code=303)

    return app


app = create_app()
