"""Jeden format daty i godziny dla całej aplikacji, wybierany w Ustawieniach."""
from __future__ import annotations

from datetime import date

# klucz ustawienia -> (wzorzec Pythona, wzorzec Qt)
FORMATS = {
    "dmy": ("%d.%m.%Y", "dd.MM.yyyy"),
    "dmy-dash": ("%d-%m-%Y", "dd-MM-yyyy"),
    "iso": ("%Y-%m-%d", "yyyy-MM-dd"),
    "mdy": ("%m/%d/%Y", "MM/dd/yyyy"),
}
DEFAULT = "dmy"
_current = DEFAULT
# zegar: klucz -> (godzina z minutami, z sekundami, wzorzec Qt)
CLOCKS = {
    "24h": ("%H:%M", "%H:%M:%S", "HH:mm"),
    # "{ampm}" zamiast %p: przy polskich ustawieniach systemu %p jest puste
    "12h": ("%I:%M {ampm}", "%I:%M:%S {ampm}", "h:mm AP"),
}
DEFAULT_CLOCK = "24h"
_clock = DEFAULT_CLOCK


def normalize_clock(key: str) -> str:
    return key if key in CLOCKS else DEFAULT_CLOCK


def set_clock(key: str) -> None:
    global _clock
    _clock = normalize_clock(key)


def qt_time_pattern(key: str = "") -> str:
    return CLOCKS[normalize_clock(key or _clock)][2]


def normalize(key: str) -> str:
    return key if key in FORMATS else DEFAULT


def set_current(key: str) -> None:
    global _current
    _current = normalize(key)


def qt_pattern(key: str = "") -> str:
    return FORMATS[normalize(key or _current)][1]


def format_date(value: date) -> str:
    return value.strftime(FORMATS[_current][0])


def format_datetime(value: date, *, seconds: bool = False) -> str:
    text = value.strftime(FORMATS[_current][0] + " " + CLOCKS[_clock][1 if seconds else 0])
    return text.replace("{ampm}", "PM" if getattr(value, "hour", 0) >= 12 else "AM")
