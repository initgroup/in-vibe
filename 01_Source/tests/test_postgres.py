import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import psycopg
from psycopg import sql

from app.config import Settings
from app.db import make_pool
from app.domain import BookingResult
from app.repository import Repository
from scripts.migrate import migrate


class PostgreSQLTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = Settings.load()
        cls.settings = replace(config, pool_min=1, pool_max=max(config.pool_max, 2))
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
            count = conn.execute(
                "SELECT count(*) AS n FROM schema_migrations WHERE name = '001_initial.sql'"
            ).fetchone()["n"]
            seeded = conn.execute(
                "SELECT count(*) AS n FROM seminars WHERE title = %s", ("바이브코딩 실습 세미나",)
            ).fetchone()["n"]
        self.assertEqual((count, seeded), (1, 1))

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

    def test_retry_does_not_duplicate(self):
        session_id, attendee = self.fresh_seminar(), uuid4()
        self.assertEqual(self.repo.book(session_id, attendee), BookingResult.CREATED)
        self.assertEqual(self.repo.book(session_id, attendee), BookingResult.ALREADY_BOOKED)
        self.assertEqual(self.repo.get(session_id).remaining, 0)

    def test_exception_rolls_back_before_connection_returns(self):
        with self.assertRaises(RuntimeError), self.pool.connection() as conn, conn.transaction():
            conn.execute("INSERT INTO seminars (title, capacity) VALUES (%s, 1)", ("롤백 전용",))
            raise RuntimeError("테스트용 작업 중단")
        with self.pool.connection() as conn:
            count = conn.execute(
                "SELECT count(*) AS n FROM seminars WHERE title = %s", ("롤백 전용",)
            ).fetchone()["n"]
        self.assertEqual(count, 0)
