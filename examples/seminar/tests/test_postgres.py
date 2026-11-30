import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql

from harness.check_db import require_test_database
from scripts.migrate import migrate
from src.config import ROOT, Settings
from src.db import make_pool
from src.domain import BookingResult
from src.repository import Repository


class PostgreSQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.settings = Settings(
            **require_test_database(), pool_min=1, pool_max=2, origin="http://127.0.0.1:8000"
        )
        cls.schema = "seminar_test_" + uuid4().hex
        with psycopg.connect(**cls.settings.connection_kwargs()) as admin:
            admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(cls.schema)))
        cls.addClassCleanup(cls.remove_own_schema)
        migrate(cls.settings, cls.schema)
        migrate(cls.settings, cls.schema)
        cls.pool = make_pool(cls.settings, cls.schema)
        cls.addClassCleanup(cls.pool.close)
        cls.pool.open(wait=True, timeout=10)
        cls.repo = Repository(cls.pool)

    @classmethod
    def remove_own_schema(cls):
        assert cls.schema.startswith("seminar_test_") and len(cls.schema) == len("seminar_test_") + 32
        with psycopg.connect(**cls.settings.connection_kwargs()) as admin:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(cls.schema)))

    def fresh_seminar(self):
        with self.pool.connection() as conn:
            return conn.execute(
                "INSERT INTO seminars (title, capacity) VALUES (%s, 1) RETURNING id", ("마지막 좌석",)
            ).fetchone()["id"]

    def test_migrations_are_idempotent(self):
        with self.pool.connection() as conn:
            names = conn.execute("SELECT name FROM schema_migrations ORDER BY name").fetchall()
            seeded = conn.execute(
                "SELECT title, count(*) AS n FROM seminars WHERE title = ANY(%s) GROUP BY title",
                (["바이브코딩 실습 세미나", "업무 자동화 실습"],),
            ).fetchall()
        self.assertEqual([row["name"] for row in names], ["001_initial.sql", "002_registration_window.sql"])
        self.assertEqual({row["title"]: row["n"] for row in seeded}, {"바이브코딩 실습 세미나": 1, "업무 자동화 실습": 1})

    def test_parallel_last_seat(self):
        session_id = self.fresh_seminar()
        barrier = Barrier(2)

        def book(attendee):
            barrier.wait(timeout=10)
            return self.repo.book(session_id, attendee)

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(book, [uuid4(), uuid4()]))
        self.assertCountEqual(outcomes, [BookingResult.CREATED, BookingResult.FULL])
        self.assertEqual(self.repo.get(session_id).enrolled, 1)

    def test_upgrade_from_first_release_preserves_existing_booking(self):
        old_schema = "seminar_test_" + uuid4().hex
        first = ROOT / "migrations/001_initial.sql"
        with psycopg.connect(**self.settings.connection_kwargs()) as admin:
            admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(old_schema)))
        try:
            with patch("scripts.migrate.migration_files", return_value=[first]):
                migrate(self.settings, old_schema)
            attendee = uuid4()
            with make_pool(self.settings, old_schema) as old_pool:
                with old_pool.connection() as conn:
                    seminar_id = conn.execute("SELECT id FROM seminars").fetchone()["id"]
                    conn.execute("INSERT INTO bookings (session_id, attendee_key) VALUES (%s,%s)",
                                 (seminar_id, attendee))
                self.assertEqual(migrate(self.settings, old_schema), ["002_registration_window.sql"])
                self.assertEqual(migrate(self.settings, old_schema), [])
                migrated = Repository(old_pool)
                self.assertEqual(migrated.book(seminar_id, attendee), BookingResult.ALREADY_BOOKED)
                self.assertEqual(migrated.book(seminar_id, uuid4()), BookingResult.FULL)
                self.assertTrue(migrated.get(seminar_id).registration_open)
        finally:
            with psycopg.connect(**self.settings.connection_kwargs()) as admin:
                admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(old_schema)))

    def test_retry_does_not_duplicate(self):
        session_id, attendee = self.fresh_seminar(), uuid4()
        self.assertEqual(self.repo.book(session_id, attendee), BookingResult.CREATED)
        self.assertEqual(self.repo.book(session_id, attendee), BookingResult.ALREADY_BOOKED)
        self.assertEqual(self.repo.get(session_id).remaining, 0)

    def test_simultaneous_double_click_records_one_row(self):
        session_id, attendee = self.fresh_seminar(), uuid4()
        barrier = Barrier(2)

        def repeat(_):
            barrier.wait(timeout=10)
            return self.repo.book(session_id, attendee)

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(repeat, range(2)))
        self.assertCountEqual(outcomes, [BookingResult.CREATED, BookingResult.ALREADY_BOOKED])
        self.assertEqual(self.repo.get(session_id).enrolled, 1)

    def test_staff_close_serializes_with_booking_and_preserves_the_result(self):
        session_id, attendee = self.fresh_seminar(), uuid4()
        barrier = Barrier(2)

        def close():
            barrier.wait(timeout=10)
            return self.repo.close_registration(session_id)

        def book():
            barrier.wait(timeout=10)
            return self.repo.book(session_id, attendee)

        with ThreadPoolExecutor(max_workers=2) as executor:
            closing = executor.submit(close)
            booking = executor.submit(book)
            self.assertTrue(closing.result())
            result = booking.result()
        self.assertIn(result, [BookingResult.CREATED, BookingResult.CLOSED])
        seminar = self.repo.get(session_id)
        self.assertFalse(seminar.registration_open)
        self.assertEqual(seminar.enrolled, int(result == BookingResult.CREATED))
        self.assertTrue(self.repo.close_registration(session_id))
        self.assertEqual(self.repo.book(session_id, uuid4()), BookingResult.CLOSED)
        expected = BookingResult.ALREADY_BOOKED if result == BookingResult.CREATED else BookingResult.CLOSED
        self.assertEqual(self.repo.book(session_id, attendee), expected)

    def test_exception_rolls_back_before_connection_returns(self):
        with self.assertRaises(RuntimeError), self.pool.connection() as conn, conn.transaction():
            conn.execute("INSERT INTO seminars (title, capacity) VALUES (%s, 1)", ("롤백 전용",))
            raise RuntimeError("테스트용 작업 중단")
        with self.pool.connection() as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM seminars WHERE title = %s", ("롤백 전용",)
            ).fetchone()["n"]
        self.assertEqual(count, 0)
