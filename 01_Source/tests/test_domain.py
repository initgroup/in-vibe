import unittest

from app.domain import BookingResult, Seminar, decide_booking


class BookingRules(unittest.TestCase):
    def test_last_seat_accepts_new_attendee(self):
        self.assertEqual(decide_booking(Seminar(1, "워크숍", 2, 1), False), BookingResult.CREATED)

    def test_full_rejects_distinct_attendee(self):
        self.assertEqual(decide_booking(Seminar(1, "워크숍", 1, 1), False), BookingResult.FULL)

    def test_repeat_remains_successful_after_last_seat(self):
        self.assertEqual(decide_booking(Seminar(1, "워크숍", 1, 1), True), BookingResult.ALREADY_BOOKED)
