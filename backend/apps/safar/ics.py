"""iCalendar (.ics) export so a trip lands in Google/Apple/Samsung calendars. Pure functions.

The calendar stores Gregorian dates; the user's own app renders them in Jalali if they use one.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date, datetime, timedelta

from .models import Trip

PRODID = "-//Jiring//Safar//FA"


# Control characters are dropped (a bare CR would start a new content line).
_CONTROL = dict.fromkeys([*range(0, 9), *range(11, 32), 127])


def _esc(text: str) -> str:
    text = text.replace("\r\n", "\n").translate(_CONTROL)
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> Iterator[str]:
    """RFC 5545: lines are limited to 75 *octets*; continuation lines start with a space."""
    raw, out = line.encode(), list[str]()
    while len(raw) > 75:
        cut = 75 if not out else 74
        while raw[cut] & 0xC0 == 0x80:  # never split a UTF-8 sequence
            cut -= 1
        out.append(raw[:cut].decode())
        raw = raw[cut:]
    out.append(raw.decode())
    yield out[0]
    yield from (" " + o for o in out[1:])


def _day(d: date) -> str:
    return d.strftime("%Y%m%d")


def trip_calendar(trip: Trip, now: datetime) -> str:
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    lines: list[str] = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{PRODID}", "CALSCALE:GREGORIAN"]
    lines += [
        "BEGIN:VEVENT", f"UID:trip-{trip.pk}@jiring", f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{_day(trip.start_date)}",
        f"DTEND;VALUE=DATE:{_day(trip.end_date + timedelta(days=1))}",
        f"SUMMARY:{_esc(trip.title)}", f"LOCATION:{_esc(trip.destination)}", "END:VEVENT",
    ]  # fmt: skip
    for i in trip.itinerary.all():
        head = ["BEGIN:VEVENT", f"UID:item-{i.pk}@jiring", f"DTSTAMP:{stamp}"]
        if i.time:
            start = datetime.combine(i.day, i.time)
            head += [
                f"DTSTART:{start:%Y%m%dT%H%M%S}",
                f"DTEND:{start + timedelta(hours=1):%Y%m%dT%H%M%S}",
            ]
        else:
            head += [
                f"DTSTART;VALUE=DATE:{_day(i.day)}",
                f"DTEND;VALUE=DATE:{_day(i.day + timedelta(days=1))}",
            ]
        head += [f"SUMMARY:{_esc(i.title)}"]
        if i.place:
            head.append(f"LOCATION:{_esc(i.place)}")
        if i.lat is not None and i.lng is not None:
            head.append(f"GEO:{i.lat};{i.lng}")
        lines += [*head, "END:VEVENT"]
    lines.append("END:VCALENDAR")
    folded = (part for line in lines for part in _fold(line))
    return "\r\n".join(folded) + "\r\n"
