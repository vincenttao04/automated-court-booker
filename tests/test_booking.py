# Standard Library
from dataclasses import dataclass, field
from datetime import datetime
from types import SimpleNamespace

# Third-Party Libraries
import pytest
import requests

# Local Application Imports
from app import booking
from app.booking import (
    extract_payment_error,
    identify_courts,
    identify_earliest_courts,
    identify_longest_courts,
    pay_court,
    process_court_schedule,
)
from app.constants import NZ_TZ, Location, Priority
from app.models import BookingInformation
from app.utils import BookingFailedError
from tests.conftest import TEST_DATE, TEST_PRICE


# Helper function: apply a booking to the schedule. The stadium allows one court
# per user per hour, so a booking blocks those hours on every court
def simulate_booking(courts: dict, info: BookingInformation) -> None:
    for court in courts.values():
        for slot in court["timetable"]:
            if info.start_time <= slot["start_time"] < info.end_time:
                slot["status"] = "Booked"


def assert_booking(
    info: BookingInformation | None, court_id: str, start: str, end: str, slots: int
) -> None:
    assert info is not None
    assert info.court_id == court_id
    assert info.court_name == f"Court {court_id}"
    assert (info.start_time, info.end_time) == (start, end)
    assert info.price == slots * TEST_PRICE
    assert info.date == TEST_DATE


# ---------- process_court_schedule ----------


def test_process_court_schedule_selects_location_and_filters_time(
    make_courts, make_criteria
):
    data = {
        "data": {
            "1": {"courts": make_courts({"1": "AAAAA"})},
            "2": {"courts": make_courts({"9": "AAAAA"})},
        }
    }
    criteria = make_criteria(
        location=Location.BOND_CRESCENT, start_time="07:00", end_time="09:00"
    )

    courts = process_court_schedule(data, criteria)

    assert list(courts) == ["1"]  # bond_crescent is location "1"
    # Start time is included, end time is excluded
    assert [s["start_time"] for s in courts["1"]["timetable"]] == ["07:00", "08:00"]


# ---------- identify_longest_courts ----------


def test_longest_books_every_sequence_longest_first(make_courts):
    courts = make_courts(
        {
            "1": "AA....AAAA...",
            "2": ".AAAA.......A",
            "3": ".....AA.AAAA.",
        }
    )
    expected = [
        ("1", "12:00", "16:00", 4),  # ties with court 2; first court wins
        ("2", "07:00", "11:00", 4),
        ("3", "16:00", "18:00", 2),
        ("1", "06:00", "07:00", 1),
        ("2", "18:00", "19:00", 1),
        ("3", "11:00", "12:00", 1),
    ]

    for court_id, start, end, slots in expected:
        info = identify_longest_courts(courts, TEST_DATE, TEST_PRICE)
        assert_booking(info, court_id, start, end, slots)
        assert info is not None
        simulate_booking(courts, info)

    assert identify_longest_courts(courts, TEST_DATE, TEST_PRICE) is None


def test_longest_returns_none_when_nothing_available(make_courts):
    courts = make_courts({"1": "....", "2": "...."})
    assert identify_longest_courts(courts, TEST_DATE, TEST_PRICE) is None


# ---------- identify_earliest_courts ----------


def test_earliest_picks_earliest_available_slot(make_courts):
    courts = make_courts({"1": "..AAA", "2": ".A..."})
    info = identify_earliest_courts(courts, TEST_DATE, TEST_PRICE)
    assert_booking(info, "2", "07:00", "08:00", 1)


def test_earliest_prefers_longest_run_from_earliest_slot(make_courts):
    courts = make_courts({"1": ".AA..", "2": ".AAAA"})
    info = identify_earliest_courts(courts, TEST_DATE, TEST_PRICE)
    assert_booking(info, "2", "07:00", "11:00", 4)


def test_earliest_tie_goes_to_first_court(make_courts):
    courts = make_courts({"1": ".AA.", "2": ".AA."})
    info = identify_earliest_courts(courts, TEST_DATE, TEST_PRICE)
    assert_booking(info, "1", "07:00", "09:00", 2)


def test_earliest_returns_none_when_nothing_available(make_courts):
    courts = make_courts({"1": "....", "2": "...."})
    assert identify_earliest_courts(courts, TEST_DATE, TEST_PRICE) is None


def test_earliest_returns_none_when_time_filter_leaves_no_slots(make_courts):
    courts = make_courts({"1": "", "2": ""})
    assert identify_earliest_courts(courts, TEST_DATE, TEST_PRICE) is None


@pytest.mark.parametrize(
    "identify", [identify_earliest_courts, identify_longest_courts]
)
def test_returns_none_when_location_has_no_courts(identify):
    assert identify({}, TEST_DATE, TEST_PRICE) is None


# ---------- identify_courts ----------


@pytest.mark.parametrize(
    ("priority", "expected"),
    [
        (Priority.EARLIEST, ("1", "06:00", "07:00", 1)),
        (Priority.LONGEST, ("2", "07:00", "11:00", 4)),
    ],
)
def test_identify_courts_uses_priority(make_courts, make_criteria, priority, expected):
    courts = make_courts({"1": "A.AAA", "2": ".AAAA"})
    info = identify_courts(courts, make_criteria(priority=priority))
    assert_booking(info, *expected)


# ---------- extract_payment_error / pay_court ----------


def test_extract_payment_error_reads_and_tidies_message():
    html = (
        '<div class="text-xl font-bold text-red-600">\n  Insufficient   credit \n</div>'
    )
    assert extract_payment_error(html) == "Insufficient credit"


def test_extract_payment_error_returns_none_without_message():
    assert extract_payment_error("") is None
    assert extract_payment_error("<html>nothing here</html>") is None


# Helper function: a real requests session whose GET returns fixed text or raises
def fake_session(
    monkeypatch: pytest.MonkeyPatch, text: str = "", error: Exception | None = None
) -> requests.Session:
    def get(url: str, timeout: int) -> SimpleNamespace:
        if error:
            raise error
        return SimpleNamespace(text=text)

    session = requests.Session()
    monkeypatch.setattr(session, "get", get)
    return session


def test_pay_court_succeeds_on_payment_success(monkeypatch):
    session = fake_session(monkeypatch, "<h1>Payment Success</h1>")
    pay_court(session, "https://signed", 1)


def test_pay_court_failure_reports_page_error(monkeypatch):
    html = '<div class="text-xl font-bold">Insufficient credit</div>'
    with pytest.raises(RuntimeError, match="COURT PAYMENT FAILED: Insufficient credit"):
        pay_court(fake_session(monkeypatch, html), "https://signed", 1)


def test_pay_court_network_error_is_reported(monkeypatch):
    session = fake_session(monkeypatch, error=requests.ConnectionError("down"))
    with pytest.raises(RuntimeError, match="COURT PAYMENT FAILED: network error"):
        pay_court(session, "https://signed", 1)


# ---------- book_all_available (retry loop) ----------

MIDNIGHT = datetime(2026, 1, 1, tzinfo=NZ_TZ)


@dataclass
class Calls:
    booked: list[str] = field(default_factory=list)  # court ids, in order
    targets: list[datetime | None] = field(default_factory=list)
    paid: int = 0
    fetched: int = 0


@pytest.fixture
def fake_flow(monkeypatch, make_criteria):
    """
    Replace the network/browser steps of book_all_available with fakes and
    run it, starting with court "A".
    outcomes: one entry per book_court call, "ok" or "fail".
    next_courts: court id identify_courts returns after each attempt, or None.
    """

    def run(
        outcomes: list[str], next_courts: list[str | None], pay_fails: bool = False
    ) -> Calls:
        calls = Calls()
        outcome_iter, court_iter = iter(outcomes), iter(next_courts)

        def book_court(info: BookingInformation, target: datetime | None) -> str:
            calls.booked.append(info.court_id)
            calls.targets.append(target)
            if next(outcome_iter) == "fail":
                raise BookingFailedError("CREATE BOOKING FAILED: booked by others")
            return "https://signed"

        def pay(session: requests.Session, url: str, count: int) -> None:
            if pay_fails:
                raise RuntimeError("COURT PAYMENT FAILED: Insufficient credit")
            calls.paid += 1

        def fetch(session: requests.Session, criteria: object) -> dict:
            calls.fetched += 1
            return {}

        def identify(schedule: dict, criteria: object) -> BookingInformation | None:
            court_id = next(court_iter)
            return BookingInformation(TEST_DATE, court_id) if court_id else None

        monkeypatch.setattr(booking, "book_court", book_court)
        monkeypatch.setattr(booking, "pay_court", pay)
        monkeypatch.setattr(booking, "get_court_schedule", fetch)
        monkeypatch.setattr(booking, "identify_courts", identify)

        booking.book_all_available(
            requests.Session(),
            make_criteria(),
            BookingInformation(TEST_DATE, "A"),
            MIDNIGHT,
        )
        return calls

    return run


def test_retry_after_failure_books_next_court(fake_flow):
    calls = fake_flow(["fail", "ok"], ["B", None])
    assert calls.booked == ["A", "B"]
    assert calls.paid == 1


def test_only_first_attempt_waits_for_target(fake_flow):
    calls = fake_flow(["fail", "ok"], ["B", None])
    assert calls.targets == [MIDNIGHT, None]


def test_stops_after_two_failures_in_a_row(fake_flow):
    calls = fake_flow(["fail", "fail", "ok"], ["B", "C"])
    assert calls.booked == ["A", "B"]
    assert calls.paid == 0


def test_success_resets_failure_count(fake_flow):
    calls = fake_flow(["fail", "ok", "fail", "ok"], ["B", "C", "D", None])
    assert calls.booked == ["A", "B", "C", "D"]
    assert calls.paid == 2


def test_payment_failure_stops_without_retry(fake_flow):
    calls = fake_flow(["ok", "ok"], ["B"], pay_fails=True)
    assert calls.booked == ["A"]
    assert calls.fetched == 0


def test_stops_when_no_courts_left_after_failure(fake_flow):
    calls = fake_flow(["fail"], [None])
    assert calls.booked == ["A"]
    assert calls.paid == 0
