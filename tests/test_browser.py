# Standard Library
import asyncio
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Self

# Third-Party Libraries
import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeoutError

# Local Application Imports
from app import browser
from app.models import BookingInformation
from app.utils import BookingFailedError
from tests.conftest import TEST_DATE

SCHEDULE_URL = "https://book.example"
BOOKING_API = "https://api.example/bookings/create"
PAYMENT_API = "https://api.example/payment/order"
PAYMENT_URL = f"{PAYMENT_API}?user_id=1&order_id=2"

BOOKING_OK = '{"status": "success"}'
SIGNED_PAGE = '<div data-url="https://pay.example/go?sig=abc&amp;order=2"></div>'


@dataclass
class FakeRequest:
    method: str


@dataclass
class FakeResponse:
    url: str
    request: FakeRequest
    body: str
    status: int = 200

    async def json(self) -> Any:
        return json.loads(self.body)

    async def text(self) -> str:
        return self.body


class ResponseWaiter:
    """Stands in for page.expect_response(): picks the response the click caused."""

    def __init__(self, page: "FakePage", predicate: Callable[[Any], bool]):
        self.page, self.predicate = page, predicate
        self.match: FakeResponse | None = None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        if exc[0] is not None:
            return
        responses = self.page.responses_for(self.page.clicked[-1])
        matches = [r for r in responses if self.predicate(r)]
        assert len(matches) == 1, f"expected 1 matching response, got {len(matches)}"
        self.match = matches[0]

    @property
    def value(self):
        async def get() -> FakeResponse | None:
            return self.match

        return get()


@dataclass
class FakePage:
    """
    A stand-in for the Playwright page. Each click returns the responses the
    real site sends, including the browser's OPTIONS preflight request.
    timeout_on: a selector that never appears (wait_for_selector times out).
    """

    booking_body: str = BOOKING_OK
    payment_body: str = SIGNED_PAGE
    payment_status: int = 200
    timeout_on: str | None = None
    visited: list[str] = field(default_factory=list)
    clicked: list[str] = field(default_factory=list)

    async def goto(self, url: str, wait_until: str = "load") -> None:
        self.visited.append(url)

    async def wait_for_selector(self, selector: str, timeout: int = 30_000) -> None:
        if self.timeout_on and self.timeout_on in selector:
            raise PlaywrightTimeoutError(f"Timeout {timeout}ms exceeded")

    def expect_response(self, predicate: Callable[[Any], bool]) -> ResponseWaiter:
        return ResponseWaiter(self, predicate)

    async def click(self, selector: str) -> None:
        self.clicked.append(selector)

    def responses_for(self, selector: str) -> list[FakeResponse]:
        if "Continue" in selector:
            url, method, body, status = BOOKING_API, "POST", self.booking_body, 200
        else:
            url, method = PAYMENT_URL, "GET"
            body, status = self.payment_body, self.payment_status
        return [
            FakeResponse(url, FakeRequest("OPTIONS"), ""),
            FakeResponse(url, FakeRequest(method), body, status),
        ]


@pytest.fixture
def run_booking(monkeypatch):
    """Run the browser booking flow against a FakePage, with no Chrome or pauses."""
    monkeypatch.setattr(browser, "SCHEDULE_URL", SCHEDULE_URL)
    monkeypatch.setattr(browser, "BOOKING_API", BOOKING_API)
    monkeypatch.setattr(browser, "PAYMENT_API", PAYMENT_API)
    monkeypatch.setattr(browser, "CHROME_PROFILE_PATH", "unused")

    async def no_pause(min_s: float, max_s: float) -> None:
        pass

    monkeypatch.setattr(browser, "human_pause", no_pause)

    def run(page: FakePage) -> str:
        async def get_page(user_agent: str) -> FakePage:
            return page

        monkeypatch.setattr(browser, "_get_page", get_page)
        info = BookingInformation(TEST_DATE, "3", "Court 3", "19:00", "21:00", 54)
        return asyncio.run(browser._playwright_book_court(info, "test-agent", None))

    return run


# ---------- success ----------


def test_returns_signed_payment_url(run_booking):
    page = FakePage()
    assert run_booking(page) == "https://pay.example/go?sig=abc&order=2"
    assert page.visited[0].startswith(f"{SCHEDULE_URL}/payment/booking-info?data=")


# ---------- failures before a booking exists: retryable ----------


def test_rejected_booking_is_retryable(run_booking):
    page = FakePage(booking_body='{"status": "error", "message": "Booked by others"}')
    with pytest.raises(BookingFailedError, match="CREATE BOOKING FAILED: Booked by"):
        run_booking(page)


def test_timeout_before_continue_is_retryable(run_booking):
    with pytest.raises(BookingFailedError, match="timed out"):
        run_booking(FakePage(timeout_on="Continue"))


# ---------- failures after Continue: not retryable ----------


def test_timeout_after_continue_is_not_retryable(run_booking):
    with pytest.raises(RuntimeError, match="timed out") as error:
        run_booking(FakePage(timeout_on="Pay Now"))
    assert not isinstance(error.value, BookingFailedError)


def test_payment_error_reports_server_message(run_booking):
    page = FakePage(
        payment_body='{"status": "error", "message": "Security verification failed"}',
        payment_status=422,
    )
    with pytest.raises(RuntimeError) as error:
        run_booking(page)
    assert str(error.value) == (
        "COURT PAYMENT FAILED: Security verification failed (HTTP 422)"
    )
    assert not isinstance(error.value, BookingFailedError)


@pytest.mark.parametrize("body", ["<html>no signed url</html>", "[]"])
def test_payment_without_signed_url_reports_generic_error(run_booking, body):
    with pytest.raises(RuntimeError, match="could not find signed payment URL"):
        run_booking(FakePage(payment_body=body, payment_status=500))


# ---------- configuration ----------


def test_missing_payment_api_fails_before_opening_page(run_booking, monkeypatch):
    monkeypatch.setattr(browser, "PAYMENT_API", None)
    page = FakePage()
    with pytest.raises(RuntimeError, match="missing env variable"):
        run_booking(page)
    assert page.visited == []
