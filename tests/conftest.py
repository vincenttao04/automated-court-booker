# Third-Party Libraries
import pytest

# Local Application Imports
from app.constants import Location, Priority
from app.models import BookingCriteria

TEST_DATE = "2026-01-01"
TEST_PRICE = 27


def build_courts(layout: dict[str, str], first_hour: int = 6) -> dict:
    """
    Build court schedule data from compact strings, one character per hourly slot.
    "A" is available, anything else is booked. e.g. {"1": "AA.A"} gives Court 1
    with 06:00-08:00 available, 08:00-09:00 booked and 09:00-10:00 available.
    """
    return {
        court_id: {
            "court": {"id": int(court_id), "name": f"Court {court_id}"},
            "timetable": [
                {
                    "start_time": f"{first_hour + i:02d}:00",
                    "end_time": f"{first_hour + i + 1:02d}:00",
                    "status": "Available" if slot == "A" else "Booked",
                }
                for i, slot in enumerate(pattern)
            ],
        }
        for court_id, pattern in layout.items()
    }


def build_criteria(
    date: str = TEST_DATE,
    start_time: str = "06:00",
    end_time: str = "23:00",
    location: Location = Location.BOND_CRESCENT,
    priority: Priority = Priority.EARLIEST,
    price: int = TEST_PRICE,
) -> BookingCriteria:
    return BookingCriteria(date, start_time, end_time, location, priority, price)


@pytest.fixture
def make_courts():
    return build_courts


@pytest.fixture
def make_criteria():
    return build_criteria
