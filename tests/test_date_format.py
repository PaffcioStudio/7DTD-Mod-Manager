"""Format daty i godziny z Ustawień."""
from datetime import datetime

from services import date_format


def test_date_and_clock_choices():
    moment = datetime(2026, 12, 7, 14, 5, 9)
    try:
        assert date_format.format_datetime(moment) == "07.12.2026 14:05"
        date_format.set_current("iso")
        date_format.set_clock("12h")
        assert date_format.format_datetime(moment, seconds=True) == "2026-12-07 02:05:09 PM"
        date_format.set_current("nieznany")
        assert date_format.format_date(moment) == "07.12.2026"
    finally:
        date_format.set_current(date_format.DEFAULT)
        date_format.set_clock(date_format.DEFAULT_CLOCK)
