"""Pure budget math. No Django, no I/O.

Budgets are per category and per *Jalali* month (the month people actually think in). A budget
raises an alert the first time a month's spending reaches each threshold; the (budget, month,
level) key is unique, so it is raised once, however many expenses arrive.
"""

from __future__ import annotations

from datetime import date, timedelta

import jdatetime

LEVELS = (80, 100)  # percent of the limit
CATEGORY_FA = {
    "food": "خوراک",
    "transport": "رفت‌وآمد",
    "stay": "اقامت",
    "shopping": "خرید",
    "bills": "قبض",
    "fun": "تفریح",
    "other": "متفرقه",
}


def jalali_month(d: date) -> tuple[date, date, str]:
    """(first day, last day, "YYYY-MM") of the Jalali month containing `d`."""
    j = jdatetime.date.fromgregorian(date=d)
    first = j.replace(day=1).togregorian()
    nxt = (j.replace(day=1) + timedelta(days=32)).replace(day=1).togregorian()
    return first, nxt - timedelta(days=1), f"{j.year:04d}-{j.month:02d}"


def percent(spent: int, limit: int) -> int:
    return spent * 100 // limit if limit > 0 else 0


def levels_reached(spent: int, limit: int) -> list[int]:
    """Every threshold the spending has reached (not only the highest), e.g. a big first expense
    that jumps straight past 100 % also counts as having passed 80 %."""
    return [lv for lv in LEVELS if spent * 100 >= limit * lv]


def state(spent: int, limit: int) -> str:
    return "over" if spent >= limit else "warn" if spent * 100 >= limit * LEVELS[0] else "ok"
