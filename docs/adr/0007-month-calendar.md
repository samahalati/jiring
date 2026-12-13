# ADR 0007: month calendar on Today

Status: accepted

## Context
Today showed one date. People plan in months: "when is the rent due, who has a birthday, is the
trip before or after Nowruz?". Everything needed already lives in the circle (expenses, trips,
meal plan, recurring bills) but not on a calendar, and there was nowhere to put a plain note.

## Decision
- `GET circles/{c}/calendar/?year=1405&month=9` returns **one Jalali month, day by day**: holiday
  flags and occasions, spending (count and total), notes, planned meals, trips covering the day and
  upcoming recurring bills. It is a read model in `emrooz` (the top layer), built in a **fixed number
  of queries** (a month with a lot on it costs what an empty one costs; `tests/test_calendar.py`).
- `CalendarNote` (circle, day, title, optional text, author) is the only new table. Members add
  notes (`EDIT_CALENDAR`); the author or an admin (`MANAGE_CALENDAR`) removes them. At most 20 per
  day and within three years of today, so a cell stays readable.
- The UI is the full month grid (Saturday first, Friday marked). A day is a 44 px+ button whose
  accessible name lists everything on it; dots are explained by a legend, never colour alone. Tapping
  a day opens a sheet: what is there, and three adds: expense (pre-dated to that day), note, meal.

## Consequences
- Adding to a day reuses the existing expense and meal sheets, so validation, offline queueing and
  permissions stay in one place.
- `tests/test_query_budget.py` now guards every read endpoint against N+1 as data grows.
