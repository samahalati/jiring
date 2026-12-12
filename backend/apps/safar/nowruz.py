"""Nowruz (Persian new year) planning helper: official holidays and sensible trip windows.

Pure functions over the Jalali calendar (`jdatetime`); no I/O, so they are trivially testable.
Official Nowruz holidays: 1-4 Farvardin, plus 12 (Islamic Republic day) and 13 (Sizdah Bedar).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, cast

import jdatetime

HOLIDAYS = (1, 2, 3, 4, 12, 13)


@dataclass(frozen=True)
class Window:
    key: str
    title: str
    start: date
    end: date

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1


def _day(year: int, day: int) -> date:
    return cast(date, jdatetime.date(year, 1, day).togregorian())


def holidays(year: int) -> list[date]:
    return [_day(year, d) for d in HOLIDAYS]


def windows(year: int) -> list[Window]:
    """Trip windows people actually plan around, shortest first."""
    return [
        Window("holidays", "تعطیلات رسمی (۱ تا ۴ فروردین)", _day(year, 1), _day(year, 4)),
        Window("sizdah", "پل سیزده‌به‌در (۱۰ تا ۱۳ فروردین)", _day(year, 10), _day(year, 13)),
        Window("full", "از عید تا سیزده (۱ تا ۱۳ فروردین)", _day(year, 1), _day(year, 13)),
    ]


def is_holiday(day: date, year: int) -> bool:
    return day in holidays(year)


def overview(year: int) -> dict[str, Any]:
    new_year = _day(year, 1)
    return {
        "year": year,
        "new_year": new_year,
        "weekday": jdatetime.date(year, 1, 1).strftime("%A"),
        "holidays": holidays(year),
        "windows": windows(year),
        "last_day_of_year": new_year - timedelta(days=1),
    }


def upcoming_year(today: date) -> int:
    """The Jalali year whose Nowruz is next (or ongoing within its 13 days)."""
    year = int(jdatetime.date.fromgregorian(date=today).year)
    return year if today <= _day(year, 13) else year + 1
