"""2026-12-03: Thursday's weekly.yml firing landed on Friday, asked what
Friday is owed, and the week's Breakdown was never written."""
from datetime import date

import pytest

import firing

THURSDAY, FRIDAY = date(2026, 12, 3), date(2026, 12, 4)


def test_a_firing_a_day_late_is_for_the_day_it_was_asked_for():
    assert firing.intended_day("17 6,8,10,12 * * 4", FRIDAY) == THURSDAY


def test_an_on_time_firing_is_for_today():
    assert firing.intended_day("17 6,8,10,12 * * 4", THURSDAY) == THURSDAY


def test_sunday_late_into_monday_stays_in_the_old_week():
    assert firing.intended_day("17 6 * * 0", date(2026, 12, 7)) == date(2026, 12, 6)
    assert firing.intended_day("17 6 * * 7", date(2026, 12, 7)) == date(2026, 12, 6)


def test_a_dispatch_is_for_today():
    assert firing.intended_day("", FRIDAY) == FRIDAY


def test_a_line_with_several_weekdays_is_refused():
    with pytest.raises(ValueError):
        firing.intended_day("17 6 * * 1,3,5", FRIDAY)
