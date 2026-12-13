"""The circle's "today": one read model that gathers what matters now from every module."""

from __future__ import annotations

import dataclasses
from datetime import date, timedelta
from typing import Any

from django.conf import settings
from django.db.models import Count, Q, Sum

from apps.ashpazi import selectors as ashpazi
from apps.ashpazi.models import MealPlanEntry, PantryItem
from apps.circles.models import Membership
from apps.ledger import schedule
from apps.ledger import selectors as ledger
from apps.ledger.models import Expense, RecurringExpense, Settlement
from apps.safar.models import ItineraryItem, Trip

from . import calendar, hijri, prayer
from .models import CalendarNote

EXPIRY_WINDOW = 3  # days
RECURRING_WINDOW = 7
TRIP_LOOKAHEAD = 180


def _money(me: Membership, today: date) -> dict[str, Any]:
    circle = me.circle
    balance = ledger.balances(circle).get(me.pk)
    due = RecurringExpense.objects.filter(
        circle=circle, active=True, next_due__lte=today + timedelta(days=RECURRING_WINDOW)
    )
    return {
        "balance": balance.rials if balance else 0,
        "to_confirm": Settlement.objects.filter(
            circle=circle, receiver=me, status=Settlement.Status.PENDING
        ).count(),
        "budgets": [r for r in ledger.budget_status(circle, today)["rows"] if r["state"] != "ok"],
        "recurring_due": [
            {"id": r.pk, "description": r.description, "amount": r.amount, "next_due": r.next_due}
            for r in due.order_by("next_due")[:5]
        ],
    }


def _dinner_suggestion(me: Membership) -> dict[str, Any] | None:
    """The best thing to cook tonight from what the circle has shared: nothing missing first, then
    the one that rescues expiring ingredients, then the cheapest top-up. At most 2 missing items,
    otherwise it is a shopping trip, not a suggestion."""
    rows = ashpazi.what_can_i_make(me.circle, me, scope="circle", max_missing=2)
    if not rows:
        return None
    recipe, match, servings = rows[0]
    return {
        "recipe": recipe.pk,
        "title": recipe.title,
        "servings": servings,
        "missing": [m.name for m in match.missing],
        "missing_cost": match.missing_cost,
        "uses_expiring": match.uses_expiring,
    }


def _cook(me: Membership, today: date) -> dict[str, Any]:
    meals = MealPlanEntry.objects.filter(circle=me.circle, day=today).select_related("recipe")
    items = (
        PantryItem.objects.filter(circle=me.circle, expires_on__isnull=False)
        .filter(expires_on__lte=today + timedelta(days=EXPIRY_WINDOW), expires_on__gte=today)
        .filter(Q(shared=True) | Q(owner=me))  # others' private items stay private
        .select_related("ingredient")
        .order_by("expires_on")
    )
    planned = {m.meal for m in meals}
    return {
        "suggestion": None if "dinner" in planned else _dinner_suggestion(me),
        "meals": [
            {"meal": m.meal, "title": m.recipe.title, "servings": m.servings}
            for m in meals.order_by("meal")
        ],
        "expiring": [
            {
                "name": p.ingredient.name,
                "days_left": (p.expires_on - today).days if p.expires_on else 0,
                "mine": p.owner_id == me.pk,
            }
            for p in items[:6]
        ],
    }


def _trip(me: Membership, today: date) -> dict[str, Any] | None:
    trips = Trip.objects.filter(circle=me.circle).exclude(status=Trip.Status.CANCELLED)
    if (
        active := trips.filter(start_date__lte=today, end_date__gte=today)
        .order_by("start_date")
        .first()
    ):
        plan = ItineraryItem.objects.filter(trip=active, day=today).order_by("time", "id")
        return {
            "kind": "active",
            "id": active.pk,
            "title": active.title,
            "day_number": (today - active.start_date).days + 1,
            "days_total": (active.end_date - active.start_date).days + 1,
            "items": [{"time": i.time, "title": i.title, "place": i.place} for i in plan[:5]],
        }
    soon = (
        trips.filter(start_date__gt=today, start_date__lte=today + timedelta(days=TRIP_LOOKAHEAD))
        .order_by("start_date")
        .first()
    )
    if soon:
        return {
            "kind": "upcoming",
            "id": soon.pk,
            "title": soon.title,
            "days_to_go": (soon.start_date - today).days,
            "items": [],
        }
    return None


def _lunar(today: date) -> list[dict[str, Any]]:
    hit = hijri.occasion_on(today)
    return [{"name": hit[0], "likely_holiday": hit[1]}] if hit else []


def today_digest(me: Membership, today: date) -> dict[str, Any]:
    info = calendar.describe(today)
    return {
        "date": today,
        "jalali": {
            "year": info.year,
            "month": info.month,
            "day": info.day,
            "month_name": info.month_name,
        },
        "weekday": info.weekday,
        "is_friday": info.is_friday,
        "is_holiday": info.is_holiday,
        "occasions": list(info.occasions),
        "lunar": _lunar(today),
        "prayer": dataclasses.asdict(
            prayer.times_for(today, settings.EMROOZ_LAT, settings.EMROOZ_LNG)
        ),
        "calendar_note": hijri.NOTE,
        "money": _money(me, today),
        "cook": _cook(me, today),
        "trip": _trip(me, today),
    }


def _recurring_in(circle_id: Any, start: date, end: date) -> dict[date, list[dict[str, Any]]]:
    """Upcoming occurrences of every active rule inside [start, end]. Past ones are already
    ordinary expenses; the walk starts at `next_due` and is capped, so a daily rule is cheap."""
    out: dict[date, list[dict[str, Any]]] = {}
    for r in RecurringExpense.objects.filter(circle_id=circle_id, active=True, next_due__lte=end):
        due = r.next_due
        for _ in range(62):
            if due > end:
                break
            if due >= start:
                out.setdefault(due, []).append(
                    {"id": r.pk, "description": r.description, "amount": r.amount}
                )
            due = schedule.next_after(
                due, unit=r.unit, every=r.every, calendar=r.calendar, anchor=r.anchor_day
            )
    return out


def month_view(me: Membership, year: int, month: int) -> dict[str, Any]:
    """Everything the circle has on each day of one Jalali month, in a fixed number of queries
    (never one per day): spending, notes, trips, meals and upcoming recurring bills."""
    start, end = calendar.month_bounds(year, month)
    circle = me.circle
    spent = {
        row["spent_on"]: row
        for row in Expense.objects.filter(
            circle=circle, voided_at__isnull=True, spent_on__range=(start, end)
        )
        .values("spent_on")
        .annotate(count=Count("id"), total=Sum("amount"))
    }
    notes: dict[date, list[dict[str, Any]]] = {}
    for n in CalendarNote.objects.filter(circle=circle, on__range=(start, end)):
        notes.setdefault(n.on, []).append(
            {"id": n.pk, "title": n.title, "note": n.note, "mine": n.created_by_id == me.pk}
        )
    meals: dict[date, list[dict[str, Any]]] = {}
    for m in MealPlanEntry.objects.filter(circle=circle, day__range=(start, end)).select_related(
        "recipe"
    ):
        meals.setdefault(m.day, []).append(
            {"id": m.pk, "meal": m.meal, "title": m.recipe.title, "cooked": bool(m.cooked_at)}
        )
    trips = list(
        Trip.objects.filter(circle=circle, start_date__lte=end, end_date__gte=start).exclude(
            status=Trip.Status.CANCELLED
        )
    )
    recurring = _recurring_in(circle.pk, start, end)

    days: list[dict[str, Any]] = []
    for offset in range((end - start).days + 1):
        d = start + timedelta(days=offset)
        info = calendar.describe(d)
        row = spent.get(d)
        lunar = _lunar(d)
        days.append(
            {
                "date": d,
                "day": info.day,
                "weekday": info.weekday,
                "is_friday": info.is_friday,
                "is_holiday": info.is_holiday or any(x["likely_holiday"] for x in lunar),
                "occasions": list(info.occasions) + [x["name"] for x in lunar],
                "expenses": {"count": row["count"], "total": row["total"]} if row else None,
                "notes": notes.get(d, []),
                "meals": meals.get(d, []),
                "trips": [
                    {"id": t.pk, "title": t.title} for t in trips if t.start_date <= d <= t.end_date
                ],
                "recurring": recurring.get(d, []),
            }
        )
    first = calendar.describe(start)
    return {
        "year": year,
        "month": month,
        "month_name": first.month_name,
        "start": start,
        "end": end,
        "leading_blanks": calendar.WEEKDAYS.index(first.weekday),  # Saturday-first grid
        "days": days,
    }
