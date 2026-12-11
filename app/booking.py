# Standard Library
import os
import re
from datetime import datetime

# Third-Party Libraries
import requests
from dotenv import load_dotenv

# Local Application Imports
from app.browser import browser_book_court
from app.constants import MAX_CONSECUTIVE_FAILURES, Priority
from app.models import BookingCriteria, BookingInformation
from app.utils import BookingFailedError, check_status

load_dotenv()


# Helper function: clean and filter court schedule data based on booking criteria
def process_court_schedule(data: dict, criteria: BookingCriteria) -> dict:
    # Extract stadium specific court availability
    data = data["data"][criteria.location_id]["courts"]

    # Filter courts only within the desired time range
    if criteria.start_time and criteria.end_time:
        for court_data in data.values():
            timetable = court_data["timetable"]

            court_data["timetable"] = [
                slot
                for slot in timetable
                if criteria.start_time <= slot["start_time"] < criteria.end_time
            ]

    return data


# Helper function: extract payment error message from HTML response
def extract_payment_error(text: str) -> str | None:
    if not text:
        return None

    # Use regex to find the error message within the HTML content
    match = re.search(
        r'<div class="text-xl font-bold[^"]*">\s*(.*?)\s*</div>',
        text,
        re.IGNORECASE | re.DOTALL,
    )

    if match:
        return " ".join(match.group(1).split())

    return None


# Helper function: identify courts based on user's priority preference
def identify_courts(data: dict, criteria: BookingCriteria) -> BookingInformation | None:
    print("identifying courts based on priority:", criteria.priority.value)
    return PRIORITY_HANDLER[criteria.priority](data, criteria.date, criteria.price)


def get_court_schedule(
    session: requests.Session,
    criteria: BookingCriteria,
) -> dict:
    # Fetch request payload
    court_schedule_api = os.getenv("COURT_SCHEDULE_API")
    if not court_schedule_api:
        raise RuntimeError(
            "FETCH COURT AVAILABILITY FAILED: missing env variable(s) - COURT_SCHEDULE_API"
        )
    url = f"{court_schedule_api}{criteria.date}"

    # Make fetch court availability GET request
    try:
        response = session.get(url, timeout=15)
    except requests.RequestException as e:
        raise RuntimeError(f"FETCH COURT AVAILABILITY FAILED: network error - {e}")

    data = response.json()

    # Check if fetch court availability was successful
    check_status(data, "FETCH COURT AVAILABILITY")

    print(
        f"fetch court schedule: {criteria.location_name}, {criteria.date}, between {criteria.start_time} and {criteria.end_time}"
    )

    return process_court_schedule(data, criteria)


def identify_earliest_courts(
    data: dict, date: str, price: int
) -> BookingInformation | None:
    if not data:
        return None
    
    search_index = 0
    # Every court has the same number of slots, so use the first one's timetable length
    first_court = next(iter(data.values()))
    max_slots = len(first_court["timetable"])

    while search_index < max_slots:
        found_available = False

        for court_info in data.values():
            if court_info["timetable"][search_index]["status"] == "Available":
                found_available = True
                break

        if found_available:
            break

        search_index += 1

    # Check if any court availability was found
    if search_index == max_slots:
        print("no available courts found\n")
        return None

    booking_info = BookingInformation(date)
    best_length = 0

    for court_number, court_info in data.items():
        timetable = court_info["timetable"]

        # Court must be available at the beginning of the search window
        if timetable[search_index]["status"] != "Available":
            continue

        current_length = 0
        court_name = court_info["court"][
            "name"
        ]  # note court_id and court_name mismatch for corinthian_drive

        start_time = timetable[search_index]["start_time"]
        end_time = start_time

        # Count contiguous availability from the earliest available slot
        for slot in timetable[search_index:]:
            if slot["status"] != "Available":
                break

            current_length += 1
            end_time = slot["end_time"]

        if current_length > best_length:
            booking_info.court_id = court_number
            booking_info.court_name = court_name
            booking_info.start_time = start_time
            booking_info.end_time = end_time

            best_length = current_length

    booking_info.price = best_length * price

    print(f"longest availability: {best_length} slots/hours")
    print(
        f"{booking_info.court_name.lower()}, between {booking_info.start_time} and {booking_info.end_time}\n"
    )

    return booking_info


def identify_longest_courts(
    data: dict, date: str, price: int
) -> BookingInformation | None:
    booking_info = BookingInformation(date)
    best_length = 0

    for court_number, court_info in data.items():
        current_length = 0
        current_start = ""
        court_name = court_info["court"][
            "name"
        ]  # note court_id and court_name mismatch for corinthian_drive

        for slot in court_info["timetable"]:
            if slot["status"] == "Available":
                if current_length == 0:
                    current_start = slot["start_time"]
                current_length += 1

                if current_length > best_length:
                    booking_info.court_id = court_number
                    booking_info.court_name = court_name
                    booking_info.start_time = current_start
                    booking_info.end_time = slot["end_time"]

                    best_length = current_length
            else:
                current_length = 0
                current_start = ""

    # Check if any court availability was found
    if best_length == 0:
        print("no available courts found\n")
        return None

    booking_info.price = best_length * price

    print(f"longest availability: {best_length} slots/hours")
    print(
        f"{booking_info.court_name.lower()}, between {booking_info.start_time} and {booking_info.end_time}\n"
    )

    return booking_info


# Positioned here because it references the two identify_* functions above by name, which must already be defined.
PRIORITY_HANDLER = {
    Priority.EARLIEST: identify_earliest_courts,
    Priority.LONGEST: identify_longest_courts,
}


def book_court(booking_info: BookingInformation, target: datetime | None) -> str:
    # Book court with browser automation
    return browser_book_court(booking_info, target)  # returns the signed payment URL


def pay_court(session: requests.Session, signed_payment_url: str, count: int) -> None:
    # Make court payment GET request
    try:
        payment_response = session.get(signed_payment_url, timeout=15)
    except requests.RequestException as e:
        raise RuntimeError(f"COURT PAYMENT FAILED: network error - {e}")

    # Check if court payment was successful
    if "Payment Success" not in payment_response.text:
        error_message = extract_payment_error(payment_response.text)
        raise RuntimeError(f"COURT PAYMENT FAILED: {error_message or 'Unknown error'}")

    print(
        f"({count}) court payment successful - check email for confirmation/receipt\n"
    )


def book_all_available(
    session: requests.Session,
    criteria: BookingCriteria,
    booking_info: BookingInformation | None,
    target: datetime | None,
):
    count = 1
    failures = 0
    while booking_info is not None:
        try:
            try:
                signed_payment_url = book_court(booking_info, target)
            except BookingFailedError as e:
                # No booking was created, so refetch the schedule and try the next court
                failures += 1
                print(f"Error: {e}")
                if failures >= MAX_CONSECUTIVE_FAILURES:
                    print(f"stopping after {failures} failed bookings in a row\n")
                    break
                print("retrying with the next available court\n")
            else:
                failures = 0
                pay_court(session, signed_payment_url, count)
                count += 1

            schedule = get_court_schedule(session, criteria)
            booking_info = identify_courts(schedule, criteria)

            target = None  # only first booking waits; later cycles fire immediately

        except RuntimeError as e:
            print(f"Error: {e}")
            break
