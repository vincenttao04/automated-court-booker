# Standard Library
from datetime import datetime, tzinfo
from typing import Self

# Third-Party Libraries
import pytest

# Local Application Imports
from app import scheduler
from app.constants import NZ_TZ, Location, Priority

# Thursday 1 January 2026, two minutes before midnight (NZ time)
NOW = datetime(2026, 1, 1, 23, 58, tzinfo=NZ_TZ)


@pytest.fixture
def freeze_time(monkeypatch):
    """Make scheduler's datetime.now() return a fixed moment."""

    def freeze(moment: datetime) -> None:
        class FrozenDateTime(datetime):
            @classmethod
            def now(cls, tz: tzinfo | None = None) -> Self:
                return cls.fromtimestamp(moment.timestamp(), tz)

        monkeypatch.setattr(scheduler, "datetime", FrozenDateTime)

    return freeze


@pytest.fixture(autouse=True)
def fixed_constants(monkeypatch):
    # Pin the timing constants so tests do not depend on values in constants.py
    monkeypatch.setattr(scheduler, "TARGET_TIME", "00:00:00")
    monkeypatch.setattr(scheduler, "MAX_WAIT_SECONDS", 121)
    monkeypatch.setattr(scheduler, "WEEKS_IN_ADVANCE", 3)
    monkeypatch.setattr(scheduler, "DAYS_IN_ADVANCE", 1)


# ---------- resolve_target ----------


def test_resolve_target_rolls_over_to_next_midnight(freeze_time):
    freeze_time(datetime(2026, 1, 1, 23, 59, tzinfo=NZ_TZ))
    assert scheduler.resolve_target() == datetime(2026, 1, 2, tzinfo=NZ_TZ)


def test_resolve_target_accepts_wait_at_the_limit(freeze_time):
    freeze_time(datetime(2026, 1, 1, 23, 57, 59, tzinfo=NZ_TZ))  # 121s away
    assert scheduler.resolve_target() == datetime(2026, 1, 2, tzinfo=NZ_TZ)


def test_resolve_target_gives_up_when_too_far_away(freeze_time):
    freeze_time(datetime(2026, 1, 1, 23, 57, 58, tzinfo=NZ_TZ))  # 122s away
    assert scheduler.resolve_target() is None


def test_resolve_target_gives_up_when_started_after_target(freeze_time):
    # Laptop woke up late: next target is almost a day away
    freeze_time(datetime(2026, 1, 2, 0, 58, tzinfo=NZ_TZ))
    assert scheduler.resolve_target() is None


# ---------- fetch_criteria ----------


@pytest.fixture
def use_config(monkeypatch):
    def use(config: dict) -> None:
        monkeypatch.setattr(scheduler, "load_config", lambda: config)

    return use


def test_fetch_criteria_uses_booking_date_and_its_schedule(freeze_time, use_config):
    freeze_time(NOW)
    use_config(
        {
            "price_per_court": 30,
            "schedule": {
                "thursday": {"start": "08:00", "end": "09:00"},
                "friday": {
                    "start": "19:00",
                    "end": "21:00",
                    "location": "corinthian_drive",
                    "priority": "longest",
                },
            },
        }
    )

    criteria = scheduler.fetch_criteria()

    # 1 Jan + 3 weeks + 1 day = Friday 23 Jan
    assert criteria is not None
    assert criteria.date == "2026-01-23"
    assert (criteria.start_time, criteria.end_time) == ("19:00", "21:00")
    assert criteria.location == Location.CORINTHIAN_DRIVE
    assert criteria.priority == Priority.LONGEST
    assert criteria.price == 30


def test_fetch_criteria_fills_in_defaults(freeze_time, use_config):
    freeze_time(NOW)
    use_config({"schedule": {"friday": {"start": "19:00"}}})

    criteria = scheduler.fetch_criteria()

    assert criteria is not None
    assert criteria.end_time == "23:00"
    assert criteria.location == Location.BOND_CRESCENT
    assert criteria.priority == Priority.EARLIEST
    assert criteria.price == 27


def test_fetch_criteria_defaults_start_time(freeze_time, use_config):
    freeze_time(NOW)
    use_config({"schedule": {"friday": {"end": "21:00"}}})

    criteria = scheduler.fetch_criteria()

    assert criteria is not None
    assert criteria.start_time == "06:00"


@pytest.mark.parametrize("schedule", [{"friday": None}, {"monday": {}}])
def test_fetch_criteria_returns_none_when_day_not_scheduled(
    freeze_time, use_config, schedule
):
    freeze_time(NOW)
    use_config({"schedule": schedule})
    assert scheduler.fetch_criteria() is None


def test_fetch_criteria_requires_schedule_key(use_config):
    use_config({"price_per_court": 27})
    with pytest.raises(RuntimeError, match="missing 'schedule' key"):
        scheduler.fetch_criteria()
