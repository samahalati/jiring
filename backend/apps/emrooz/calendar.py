"""Today's date in the Persian calendar, with the occasions that fall on *fixed solar* days.

Official holidays tied to the lunar (hijri) calendar (Tasua, Ashura, Eids...) move every year and
need an astronomical/official table; they are deliberately NOT computed here and the API says so.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import cast

import jdatetime

WEEKDAYS = ("شنبه", "یکشنبه", "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه")  # Sat..Fri
MONTHS = (
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
)  # fmt: skip

# (month, day) -> (name, official day off)
SOLAR: dict[tuple[int, int], tuple[str, bool]] = {
    (1, 1): ("نوروز", True),
    (1, 2): ("نوروز", True),
    (1, 3): ("نوروز", True),
    (1, 4): ("نوروز", True),
    (1, 12): ("روز جمهوری اسلامی", True),
    (1, 13): ("سیزده‌به‌در", True),
    (3, 14): ("رحلت امام خمینی", True),
    (3, 15): ("قیام ۱۵ خرداد", True),
    (9, 30): ("شب یلدا", False),
    (11, 22): ("پیروزی انقلاب اسلامی", True),
    (12, 29): ("ملی شدن صنعت نفت", True),
}
LUNAR_NOTE = "تعطیلات قمری (مثل تاسوعا و عاشورا) در این نسخه محاسبه نمی‌شود."


@dataclass(frozen=True)
class DayInfo:
    year: int
    month: int
    day: int
    weekday: str
    is_friday: bool
    occasions: tuple[str, ...]
    is_holiday: bool

    @property
    def month_name(self) -> str:
        return MONTHS[self.month - 1]


def describe(d: date) -> DayInfo:
    j = jdatetime.date.fromgregorian(date=d)
    hit = SOLAR.get((j.month, j.day))
    friday = d.weekday() == 4
    return DayInfo(
        year=j.year,
        month=j.month,
        day=j.day,
        weekday=WEEKDAYS[cast(int, j.weekday())],  # jdatetime: Saturday == 0
        is_friday=friday,
        occasions=(hit[0],) if hit else (),
        is_holiday=friday or bool(hit and hit[1]),
    )
