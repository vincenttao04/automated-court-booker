# Third-Party Libraries
import pytest

# Local Application Imports
from app.utils import BookingFailedError, check_status


def test_check_status_passes_on_success():
    check_status({"status": "success"}, "LOGIN")


def test_check_status_raises_with_server_message():
    with pytest.raises(RuntimeError, match="^LOGIN FAILED: Wrong password$"):
        check_status({"status": "error", "message": "Wrong password"}, "LOGIN")


def test_check_status_without_message():
    with pytest.raises(RuntimeError, match="^LOGIN FAILED: Unknown error$"):
        check_status({}, "LOGIN")


def test_check_status_can_raise_booking_failed_error():
    with pytest.raises(BookingFailedError, match="CREATE BOOKING FAILED"):
        check_status({"status": "error"}, "CREATE BOOKING", BookingFailedError)
