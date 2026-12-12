"""Lunar (hijri) occasions from the *tabular* Islamic calendar: pure arithmetic, no data source.

Iran announces months by moon sighting, so the real date can differ from this arithmetic by one or
two days. Hence these are shown as approximate occasions and never flip the official day-off flag.
"""

from __future__ import annotations

from datetime import date

# (hijri month, day) -> (occasion, usually an official day off)
OCCASIONS: dict[tuple[int, int], tuple[str, bool]] = {
    (1, 9): ("تاسوعای حسینی", True),
    (1, 10): ("عاشورای حسینی", True),
    (2, 20): ("اربعین حسینی", True),
    (2, 28): ("رحلت پیامبر و شهادت امام حسن", True),
    (2, 29): ("شهادت امام رضا", True),
    (3, 17): ("میلاد پیامبر و امام صادق", True),
    (6, 3): ("شهادت حضرت فاطمه", True),
    (7, 13): ("ولادت امام علی", True),
    (7, 27): ("مبعث پیامبر", True),
    (8, 15): ("نیمه شعبان", True),
    (9, 1): ("آغاز ماه رمضان", False),
    (9, 21): ("شهادت امام علی", False),
    (10, 1): ("عید فطر", True),
    (10, 25): ("شهادت امام صادق", True),
    (12, 10): ("عید قربان", True),
    (12, 18): ("عید غدیر خم", True),
}
NOTE = (
    "مناسبت‌های قمری با تقویم حسابی تخمین زده می‌شوند و ممکن است ۱ تا ۲ روز با اعلام رسمی "
    "تفاوت داشته باشند؛ تعطیلی رسمی را همان اعلام تعیین می‌کند."
)


def to_hijri(d: date) -> tuple[int, int, int]:
    """(year, month, day) in the civil tabular calendar (Kuwaiti algorithm)."""
    jdn = d.toordinal() + 1721425
    left = jdn - 1948440 + 10632
    n = (left - 1) // 10631
    left = left - 10631 * n + 354
    j = ((10985 - left) // 5316) * ((50 * left) // 17719) + (left // 5670) * ((43 * left) // 15238)
    left = left - ((30 - j) // 15) * ((17719 * j) // 50) - (j // 16) * ((15238 * j) // 43) + 29
    month = (24 * left) // 709
    return 30 * n + j - 30, month, left - (709 * month) // 24


def occasion_on(d: date) -> tuple[str, bool] | None:
    _, month, day = to_hijri(d)
    return OCCASIONS.get((month, day))
