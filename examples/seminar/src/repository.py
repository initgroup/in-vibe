from uuid import UUID

from src.domain import BookingResult, Seminar, decide_booking

SUMMARY = """
    SELECT s.id, s.title, s.capacity, s.registration_open, count(b.attendee_key)::int AS enrolled
    FROM seminars s LEFT JOIN bookings b ON b.session_id = s.id
"""


class Repository:
    def __init__(self, pool):
        self.pool = pool

    def list_sessions(self):
        with self.pool.connection() as conn:
            rows = conn.execute(SUMMARY + " GROUP BY s.id ORDER BY s.id").fetchall()
            return [Seminar(**row) for row in rows]

    def get(self, session_id):
        with self.pool.connection() as conn:
            row = conn.execute(SUMMARY + " WHERE s.id = %s GROUP BY s.id", (session_id,)).fetchone()
            return Seminar(**row) if row else None

    def is_booked(self, session_id: int, attendee: UUID):
        with self.pool.connection() as conn:
            return self._has_booking(conn, session_id, attendee)

    def close_registration(self, session_id: int) -> bool:
        # UPDATE takes the same row-level lock as book(). A repeated close keeps the same state.
        with self.pool.connection() as conn, conn.transaction():
            row = conn.execute(
                "UPDATE seminars SET registration_open = FALSE WHERE id = %s RETURNING id",
                (session_id,),
            ).fetchone()
            return row is not None

    @staticmethod
    def _has_booking(conn, session_id, attendee):
        return (
            conn.execute(
                "SELECT 1 FROM bookings WHERE session_id = %s AND attendee_key = %s",
                (session_id, attendee),
            ).fetchone()
            is not None
        )

    def book(self, session_id: int, attendee: UUID):
        # All writers of bookings take the same parent row lock. Capacity is re-read under that lock.
        with self.pool.connection() as conn, conn.transaction():
            locked = conn.execute(
                "SELECT id FROM seminars WHERE id = %s FOR UPDATE", (session_id,)
            ).fetchone()
            if not locked:
                return BookingResult.NOT_FOUND
            row = conn.execute(SUMMARY + " WHERE s.id = %s GROUP BY s.id", (session_id,)).fetchone()
            outcome = decide_booking(Seminar(**row), self._has_booking(conn, session_id, attendee))
            if outcome == BookingResult.CREATED:
                conn.execute(
                    "INSERT INTO bookings (session_id, attendee_key) VALUES (%s, %s)",
                    (session_id, attendee),
                )
            return outcome
