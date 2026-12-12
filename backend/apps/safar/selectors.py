"""Read side of Safar."""

from __future__ import annotations

import uuid
from typing import Any

from django.db.models import Count, Prefetch, Q, QuerySet, Sum

from apps.circles.models import Circle
from apps.core.exceptions import NotFound
from apps.ledger import selectors as ledger

from .models import Poll, PollOption, Trip


def trips(circle: Circle) -> QuerySet[Trip]:
    return Trip.objects.filter(circle=circle)


def get_trip(circle: Circle, trip_id: uuid.UUID) -> Trip:
    try:
        return trips(circle).get(pk=trip_id)
    except Trip.DoesNotExist as exc:
        raise NotFound("سفر پیدا نشد", code="trip_not_found") from exc


def polls(trip: Trip) -> QuerySet[Poll]:
    options = PollOption.objects.annotate(n_votes=Count("votes")).prefetch_related("votes")
    return trip.polls.prefetch_related(Prefetch("options", queryset=options))


def get_poll(trip: Trip, poll_id: uuid.UUID) -> Poll:
    try:
        return polls(trip).get(pk=poll_id)
    except Poll.DoesNotExist as exc:
        raise NotFound("نظرسنجی پیدا نشد", code="poll_not_found") from exc


def summary(trip: Trip) -> dict[str, Any]:
    """Budget vs plan vs what was really spent (read from the ledger by tag), plus progress."""
    itinerary = trip.itinerary.aggregate(c=Sum("est_cost"), days=Count("day", distinct=True))
    reserved = trip.reservations.aggregate(c=Sum("amount"))["c"] or 0
    packing = trip.packing.aggregate(total=Count("id"), done=Count("id", filter=Q(done=True)))
    planned = (itinerary["c"] or 0) + reserved
    actual = ledger.spent_with_tag(trip.circle, trip.tag)
    return {
        "budget": trip.budget,
        "planned": planned,
        "actual": actual,
        "remaining": None if trip.budget is None else trip.budget - actual,
        "over_budget": trip.budget is not None and actual > trip.budget,
        "planned_days": itinerary["days"],
        "packing_total": packing["total"],
        "packing_done": packing["done"],
        "paid_by": ledger.paid_with_tag(trip.circle, trip.tag),
    }
