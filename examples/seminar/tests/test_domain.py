import unittest

from src.domain import BookingResult, Seminar, decide_booking


class BookingRules(unittest.TestCase):
    def test_last_seat_accepts_new_attendee(self):
        self.assertEqual(decide_booking(Seminar(1, "워크숍", 2, 1), False), BookingResult.CREATED)

    def test_full_rejects_distinct_attendee(self):
        self.assertEqual(decide_booking(Seminar(1, "워크숍", 1, 1), False), BookingResult.FULL)

    def test_repeat_remains_successful_after_last_seat(self):
        self.assertEqual(decide_booking(Seminar(1, "워크숍", 1, 1), True), BookingResult.ALREADY_BOOKED)

    def test_staff_close_rejects_first_booking_even_with_a_free_seat(self):
        session = Seminar(1, "워크숍", 4, 1, registration_open=False)
        self.assertEqual(session.remaining, 3)
        self.assertFalse(session.accepting)
        self.assertEqual(decide_booking(session, False), BookingResult.CLOSED)

    def test_existing_registration_is_preserved_when_staff_closes(self):
        session = Seminar(1, "워크숍", 4, 1, registration_open=False)
        self.assertEqual(decide_booking(session, True), BookingResult.ALREADY_BOOKED)
