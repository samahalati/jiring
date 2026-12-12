"""Prayer times computed locally (no network): the University of Tehran Institute of Geophysics
method as published with the PrayTimes algorithm: Fajr 17.7 deg, Maghrib 4.5 deg below the horizon,
Isha 14 deg, Asr = shadow length 1x (Jafari/Shafi), midnight = midpoint of sunset and Fajr.

It is an astronomical approximation: expect a few minutes of difference from an official table.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from math import acos, asin, atan2, cos, degrees, radians, sin
from zoneinfo import ZoneInfo

FAJR_ANGLE, ISHA_ANGLE, MAGHRIB_ANGLE = 17.7, 14.0, 4.5
HORIZON_ANGLE = 0.833  # refraction + solar radius
METHOD = "مؤسسه ژئوفیزیک دانشگاه تهران (تقریبی)"


@dataclass(frozen=True)
class PrayerTimes:
    fajr: str
    sunrise: str
    dhuhr: str
    sunset: str
    maghrib: str
    midnight: str
    method: str = METHOD


def _julian(d: date) -> float:
    y, m = (d.year - 1, d.month + 12) if d.month <= 2 else (d.year, d.month)
    a = y // 100
    b = 2 - a + a // 4
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d.day + b - 1524.5


def _sun(jd: float) -> tuple[float, float]:
    """(declination in degrees, equation of time in hours)."""
    n = jd - 2451545.0
    g = radians((357.529 + 0.98560028 * n) % 360)
    q = (280.459 + 0.98564736 * n) % 360
    lon = radians((q + 1.915 * sin(g) + 0.020 * sin(2 * g)) % 360)
    e = radians(23.439 - 0.00000036 * n)
    ra = (degrees(atan2(cos(e) * sin(lon), cos(lon))) / 15) % 24
    return degrees(asin(sin(e) * sin(lon))), q / 15 - ra


def _hhmm(hours: float) -> str:
    minutes = round((hours % 24) * 60) % (24 * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def times_for(d: date, lat: float, lng: float, tz: str = "Asia/Tehran") -> PrayerTimes:
    offset = datetime(d.year, d.month, d.day, 12, tzinfo=ZoneInfo(tz)).utcoffset()
    shift = (
        offset.total_seconds() if offset else 0
    ) / 3600 - lng / 15  # solar-time hours -> local clock
    jd0 = _julian(d) - lng / 360

    def noon(t: float) -> float:
        return 12 - _sun(jd0 + t)[1]

    def at(angle: float, t: float, after_noon: bool) -> float:
        decl = radians(_sun(jd0 + t)[0])
        la = radians(lat)
        x = (-sin(radians(angle)) - sin(decl) * sin(la)) / (cos(decl) * cos(la))
        h = degrees(acos(max(-1.0, min(1.0, x)))) / 15
        return noon(t) + (h if after_noon else -h)

    def settle(angle: float, guess: float, after_noon: bool) -> float:
        h = guess
        for _ in range(2):  # two passes are enough for minute accuracy
            h = at(angle, h / 24, after_noon)
        return h

    fajr = settle(FAJR_ANGLE, 5, False)
    sunrise = settle(HORIZON_ANGLE, 6, False)
    sunset = settle(HORIZON_ANGLE, 18, True)
    maghrib = settle(MAGHRIB_ANGLE, 18, True)
    midnight = sunset + ((fajr - sunset) % 24) / 2
    return PrayerTimes(
        fajr=_hhmm(fajr + shift),
        sunrise=_hhmm(sunrise + shift),
        dhuhr=_hhmm(noon(0.5) + shift),
        sunset=_hhmm(sunset + shift),
        maghrib=_hhmm(maghrib + shift),
        midnight=_hhmm(midnight + shift),
    )
