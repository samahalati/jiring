"""The circle's "today": one read model that gathers what matters now from every module."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from django.db.models import Q

from apps.ashpazi.models import MealPlanEntry, PantryItem
from apps.circles.models import Membership
from apps.ledger import selectors as ledger
from apps.ledger.models import RecurringExpense, Settlement
from apps.safar.models import ItineraryItem, Trip

from . import calendar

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
        "recurring_due": [
            {"id": r.pk, "description": r.description, "amount": r.amount, "next_due": r.next_due}
            for r in due.order_by("next_due")[:5]
        ],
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
    return {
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
        "calendar_note": calendar.LUNAR_NOTE,
        "money": _money(me, today),
        "cook": _cook(me, today),
        "trip": _trip(me, today),
    }
