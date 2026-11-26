import unittest
from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient

from app.domain import BookingResult, Seminar, decide_booking
from app.main import create_app

ORIGIN = "http://testserver"


class MemoryRepository:
    def __init__(self):
        self.attendees = set()

    def get(self, session_id):
        return Seminar(1, "<샘플>", 1, len(self.attendees)) if session_id == 1 else None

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


class WebTests(unittest.TestCase):
    def setUp(self):
        self.repo = MemoryRepository()
        self.client = TestClient(create_app(SimpleNamespace(origin=ORIGIN), self.repo), base_url=ORIGIN)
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
            self.client.get("/api/sessions/1").json(), {"id": 1, "capacity": 1, "remaining": 1}
        )
        self.assertEqual(self.client.get("/sessions/2").status_code, 404)
        self.assertEqual(self.client.get("/api/sessions/2").status_code, 404)
        self.assertEqual(self.client.get("/api/sessions/0").status_code, 422)
