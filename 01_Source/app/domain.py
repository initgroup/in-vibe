from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Seminar:
    id: int
    title: str
    capacity: int
    enrolled: int

    @property
    def remaining(self):
        return max(0, self.capacity - self.enrolled)


class BookingResult(Enum):
    CREATED = "created"
    ALREADY_BOOKED = "already_booked"
    FULL = "full"
    NOT_FOUND = "not_found"


def decide_booking(seminar: Seminar, already_booked: bool) -> BookingResult:
    if already_booked:
        return BookingResult.ALREADY_BOOKED
    if seminar.remaining == 0:
        return BookingResult.FULL
    return BookingResult.CREATED
