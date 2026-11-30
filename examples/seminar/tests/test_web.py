import unittest
from secrets import token_urlsafe
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from src.domain import BookingResult, Seminar, decide_booking
from src.main import create_app

ORIGIN = "http://testserver"


class MemoryRepository:
    def __init__(self):
        self.attendees = set()
        self.registration_open = True

    def get(self, session_id):
        if session_id == 1:
            return Seminar(1, "<샘플>", 1, len(self.attendees), self.registration_open)
        return None

    def list_sessions(self):
        return [self.get(1)]

    def is_booked(self, session_id, attendee):
        return attendee in self.attendees

    def book(self, session_id, attendee):
        if not self.get(session_id):
            return BookingResult.NOT_FOUND
        result = decide_booking(self.get(session_id), self.is_booked(session_id, attendee))
        if result == BookingResult.CREATED:
            self.attendees.add(attendee)
        return result

    def close_registration(self, session_id):
        if not self.get(session_id):
            return False
        self.registration_open = False
        return True


class WebTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepository()
        self.settings = SimpleNamespace(origin=ORIGIN, staff_key=token_urlsafe(32))
        self.staff = ("staff", self.settings.staff_key)
        self.client = TestClient(create_app(self.settings, self.repo), base_url=ORIGIN)
        self.client.__enter__()
        self.addCleanup(self.client.__exit__, None, None, None)

    def prepare(self):
        result = self.client.get("/sessions/1")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.headers["cache-control"], "no-store")
        return self.client.cookies["seminar_csrf"]

    def test_semantic_mpa_is_usable_without_js_and_escapes_titles(self):
        self.assertIn("&lt;샘플&gt;", self.client.get("/").text)
        page = self.client.get("/sessions/1").text
        self.assertIn('action="/sessions/1/book"', page)
        self.assertIn('role="status"', page)
        self.assertIn('lang="ko"', page)
        self.assertIn('method="post"', page)

    def test_success_and_repeat_follow_post_redirect_get(self):
        csrf = self.prepare()
        for _ in range(2):
            response = self.client.post("/sessions/1/book", data={"csrf": csrf}, follow_redirects=False)
            self.assertEqual(response.status_code, 303)
            self.assertIn("신청을 완료", self.client.get(response.headers["location"]).text)
        self.assertEqual(len(self.repo.attendees), 1)

    def test_full_returns_conflict(self):
        csrf = self.prepare()
        self.repo.attendees.add(uuid4())
        self.assertEqual(self.client.post("/sessions/1/book", data={"csrf": csrf}).status_code, 409)

    def test_form_rejects_wrong_token_and_origin(self):
        csrf = self.prepare()
        bad = self.client.post("/sessions/1/book", data={"csrf": "0" * 32})
        other = self.client.post(
            "/sessions/1/book", data={"csrf": csrf}, headers={"Origin": "https://invalid.test"}
        )
        self.assertEqual([bad.status_code, other.status_code], [403, 403])
        self.assertEqual(len(self.repo.attendees), 0)

    def test_availability_and_missing_seminar(self):
        self.assertEqual(
            self.client.get("/api/sessions/1").json(),
            {"id": 1, "capacity": 1, "remaining": 1, "registration_open": True},
        )
        self.assertEqual(self.client.get("/sessions/2").status_code, 404)
        self.assertEqual(self.client.get("/api/sessions/2").status_code, 404)
        self.assertEqual(self.client.get("/api/sessions/0").status_code, 422)

    def test_staff_screen_and_close_action_both_require_authorization(self):
        csrf = self.prepare()
        response = self.client.get("/staff")
        self.assertEqual(response.status_code, 401)
        self.assertIn("Basic", response.headers["www-authenticate"])
        self.assertEqual(self.client.get("/staff", auth=("staff", "invalid")).status_code, 401)
        close = self.client.post("/staff/sessions/1/close", data={"csrf": csrf, "role": "staff"})
        self.assertEqual(close.status_code, 401)
        self.assertTrue(self.repo.registration_open)

    def test_staff_close_rejects_foreign_origin_and_participant_token(self):
        participant_csrf = self.prepare()
        self.assertEqual(self.client.get("/staff", auth=self.staff).status_code, 200)
        staff_csrf = self.client.cookies["seminar_staff_csrf"]
        url = "/staff/sessions/1/close"
        self.assertEqual(
            self.client.post(url, auth=self.staff, data={"csrf": participant_csrf}).status_code, 403
        )
        self.assertEqual(
            self.client.post(url, auth=self.staff, data={"csrf": staff_csrf},
                             headers={"Origin": "https://invalid.test"}).status_code, 403
        )
        self.assertTrue(self.repo.registration_open)

    def test_closed_registration_rejects_stale_form_and_preserves_seat_count(self):
        old_form = self.prepare()
        page = self.client.get("/staff", auth=self.staff)
        self.assertIn('action="/staff/sessions/1/close"', page.text)
        self.assertEqual(page.headers["cache-control"], "no-store")
        staff_csrf = self.client.cookies["seminar_staff_csrf"]
        for _ in range(2):
            close = self.client.post("/staff/sessions/1/close", auth=self.staff, data={"csrf": staff_csrf},
                                     follow_redirects=False)
            self.assertEqual(close.status_code, 303)
            self.assertEqual(close.headers["location"], "/staff")
        page = self.client.get("/sessions/1")
        self.assertIn("운영자가 접수를 종료했습니다.", page.text)
        old_post = self.client.post("/sessions/1/book", data={"csrf": old_form})
        self.assertEqual(old_post.status_code, 409)
        self.assertIn("운영자가 접수를 종료했습니다.", old_post.text)
        self.assertFalse(self.client.get("/api/sessions/1").json()["registration_open"])
        self.assertEqual(len(self.repo.attendees), 0)

    def test_staff_route_is_disabled_when_no_key_configured(self):
        self.settings.staff_key = ""
        self.assertEqual(self.client.get("/staff", auth=self.staff).status_code, 404)
        self.assertNotIn('href="/staff"', self.client.get("/").text)
