"""Pure recurrence math for recurring expenses. No Django, no I/O.

The *user chooses* the rhythm: every N days, every N weeks, or every N months - and for months,
whether "the 1st" means the 1st of the Jalali or of the Gregorian month. A day that does not exist
in a short month (the 31st, Esfand 30th) clamps to that month's last day instead of skipping it.
"""

from __future__ import annotations

from datetime import date, timedelta

import jdatetime

UNITS = ("day", "week", "month")
CALENDARS = ("jalali", "gregorian")
MAX_CATCH_UP = 12  # never back-fill more than this many occurrences in one run


def _jalali_length(year: int, month: int) -> int:
    if month <= 6:
        return 31
    if month <= 11:
        return 30
    return 30 if jdatetime.date(year, 1, 1).isleap() else 29


def _gregorian_length(year: int, month: int) -> int:
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return (nxt - date(year, month, 1)).days


def month_parts(d: date, calendar: str) -> tuple[int, int, int]:
    if calendar == "jalali":
        j = jdatetime.date.fromgregorian(date=d)
        return j.year, j.month, j.day
    return d.year, d.month, d.day


def _build(year: int, month: int, day: int, calendar: str) -> date:
    length = (_jalali_length if calendar == "jalali" else _gregorian_length)(year, month)
    day = min(day, length)
    if calendar == "jalali":
        return date.fromisoformat(jdatetime.date(year, month, day).togregorian().isoformat())
    return date(year, month, day)


def anchor_day(start: date, calendar: str) -> int:
    """The day-of-month a monthly schedule sticks to, taken from its first date."""
    return month_parts(start, calendar)[2]


def next_after(due: date, *, unit: str, every: int, calendar: str, anchor: int) -> date:
    if unit == "day":
        return due + timedelta(days=every)
    if unit == "week":
        return due + timedelta(weeks=every)
    year, month, _ = month_parts(due, calendar)
    total = year * 12 + (month - 1) + every
    return _build(total // 12, total % 12 + 1, anchor, calendar)


def upcoming(
    first: date, count: int, *, unit: str, every: int, calendar: str, anchor: int
) -> list[date]:
    out = [first]
    while len(out) < count:
        out.append(next_after(out[-1], unit=unit, every=every, calendar=calendar, anchor=anchor))
    return out
