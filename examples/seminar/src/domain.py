from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Seminar:
    id: int
    title: str
    capacity: int
    enrolled: int
    registration_open: bool = True

    @property
    def remaining(self):
        return max(0, self.capacity - self.enrolled)

    @property
    def accepting(self):
        return self.registration_open and self.remaining > 0


class BookingResult(Enum):
    CREATED = "created"
    ALREADY_BOOKED = "already_booked"
    FULL = "full"
    CLOSED = "closed"
    NOT_FOUND = "not_found"


def decide_booking(seminar: Seminar, already_booked: bool) -> BookingResult:
    if already_booked:
        return BookingResult.ALREADY_BOOKED
    if not seminar.registration_open:
        return BookingResult.CLOSED
    if seminar.remaining == 0:
        return BookingResult.FULL
    return BookingResult.CREATED
