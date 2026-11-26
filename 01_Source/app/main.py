import asyncio
import secrets
from contextlib import asynccontextmanager
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import FastAPI, Form, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from psycopg import OperationalError

from app.config import ROOT, Settings
from app.db import make_pool
from app.domain import BookingResult
from app.repository import Repository

templates = Jinja2Templates(directory=ROOT / "app/templates")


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
    app.mount("/static", StaticFiles(directory=ROOT / "app/static"), name="static")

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
    def detail_page(request: Request, session_id: int = Path(gt=0, le=2**63 - 1)):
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
        secure = urlsplit(request.app.state.config.origin).scheme == "https"
        for key, value in (("seminar_browser", str(attendee)), ("seminar_csrf", csrf)):
            response.set_cookie(key, value, httponly=True, samesite="strict", secure=secure, path="/")
        return response

    @app.post("/sessions/{session_id}/book", response_class=HTMLResponse)
    def book(
        request: Request,
        session_id: int = Path(gt=0, le=2**63 - 1),
        csrf: str = Form(min_length=20, max_length=128),
    ):
        origin = request.headers.get("origin")
        expected = request.cookies.get("seminar_csrf", "")
        attendee = browser_key(request)
        if (origin is not None and origin != request.app.state.config.origin) or not attendee:
            raise HTTPException(403, "원래 신청 화면에서 다시 시도하세요.")
        if not expected or not secrets.compare_digest(expected.encode(), csrf.encode()):
            raise HTTPException(403, "신청 화면을 새로고침하세요.")
        outcome = request.app.state.repo.book(session_id, attendee)
        if outcome == BookingResult.NOT_FOUND:
            raise HTTPException(404, "세미나를 찾을 수 없습니다.")
        if outcome == BookingResult.FULL:
            return templates.TemplateResponse(
                request, "full.html", {"session_id": session_id}, status_code=409
            )
        return RedirectResponse(f"/sessions/{session_id}", status_code=303)

    @app.get("/api/sessions/{session_id}")
    def availability(request: Request, session_id: int = Path(gt=0, le=2**63 - 1)):
        seminar = request.app.state.repo.get(session_id)
        if not seminar:
            raise HTTPException(404, "세미나를 찾을 수 없습니다.")
        return JSONResponse(
            {"id": seminar.id, "capacity": seminar.capacity, "remaining": seminar.remaining},
            headers={"Cache-Control": "no-store"},
        )

    return app


app = create_app()
