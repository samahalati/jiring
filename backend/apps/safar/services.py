"""Write side of Safar. Every function authorises through the circle's permission table."""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date
from typing import Any

from django.db import models, transaction
from django.utils import timezone

from apps.circles.models import Membership
from apps.circles.permissions import Perm, require
from apps.core.events import publish
from apps.core.exceptions import Conflict, PermissionDenied, ValidationFailed
from apps.core.money import Money
from apps.core.validation import clean_name
from apps.ledger import services as ledger
from apps.ledger.models import Category

from . import templates
from .events import PollCreated, ReservationShared, TripCreated
from .models import ItineraryItem, PackingItem, Poll, PollOption, Reservation, Trip, Vote

_LEDGER_CATEGORY = {
    Reservation.Kind.HOTEL: Category.STAY,
    Reservation.Kind.FLIGHT: Category.TRANSPORT,
    Reservation.Kind.TRAIN: Category.TRANSPORT,
    Reservation.Kind.BUS: Category.TRANSPORT,
    Reservation.Kind.CAR: Category.TRANSPORT,
}


def _check_dates(start: date, end: date) -> None:
    if end < start:
        raise ValidationFailed("تاریخ پایان قبل از شروع است", code="invalid_dates")


def _others(actor: Membership) -> list[str]:
    return [str(pk) for pk in actor.circle.memberships.values_list("pk", flat=True)]


# --- trips ---------------------------------------------------------------------------------
@transaction.atomic
def create_trip(actor: Membership, *, with_packing: bool = True, **fields: Any) -> Trip:
    require(actor, Perm.EDIT_TRIPS)
    _check_dates(fields["start_date"], fields["end_date"])
    fields["title"] = clean_name(fields["title"], field="عنوان")
    trip = Trip.objects.create(circle=actor.circle, created_by=actor, **fields)
    if with_packing:
        PackingItem.objects.bulk_create(
            PackingItem(trip=trip, title=title, qty=qty)
            for title, qty in templates.suggest(trip.kind)
        )
    publish(
        TripCreated(
            circle_id=str(trip.circle_id),
            trip_id=str(trip.pk),
            title=trip.title,
            actor_id=str(actor.pk),
            participant_ids=_others(actor),
        )
    )
    return trip


def update_trip(actor: Membership, trip: Trip, **fields: Any) -> Trip:
    require(actor, Perm.EDIT_TRIPS)
    for k, v in fields.items():
        setattr(trip, k, v)
    _check_dates(trip.start_date, trip.end_date)
    trip.save()
    return trip


def delete_trip(actor: Membership, trip: Trip) -> None:
    require(actor, Perm.MANAGE_TRIPS)
    if trip.reservations.filter(expense__isnull=False).exists():
        raise Conflict(
            "این سفر هزینه‌ی ثبت‌شده در دفتر دارد؛ به‌جای حذف، لغوش کن", code="trip_has_money"
        )
    trip.delete()


# --- generic children (itinerary / packing / reservations) ---------------------------------
def _validate_child(trip: Trip, data: dict[str, Any]) -> None:
    day = data.get("day")
    if day is not None and not trip.start_date <= day <= trip.end_date:
        raise ValidationFailed("روز برنامه خارج از بازه‌ی سفر است", code="day_out_of_range")
    assignee = data.get("assignee")
    if assignee is not None and assignee.circle_id != trip.circle_id:
        raise ValidationFailed("مسئول باید عضو همین حلقه باشد", code="bad_assignee")


def save_child[M: (ItineraryItem, PackingItem, Reservation)](
    actor: Membership, trip: Trip, model: type[M], data: dict[str, Any], instance: M | None = None
) -> M:
    require(actor, Perm.EDIT_TRIPS)
    _validate_child(trip, data)
    if instance is None:
        return model.objects.create(trip=trip, **data)
    if isinstance(instance, Reservation) and instance.expense_id and "amount" in data:
        raise Conflict("مبلغ این رزرو در دفتر ثبت شده و قابل تغییر نیست", code="reservation_locked")
    for k, v in data.items():
        setattr(instance, k, v)
    instance.save()
    return instance


def delete_child(actor: Membership, instance: models.Model) -> None:
    require(actor, Perm.EDIT_TRIPS)
    if isinstance(instance, Reservation) and instance.expense_id:
        raise Conflict("این رزرو در دفتر ثبت شده است", code="reservation_locked")
    instance.delete()


# --- reservations -> ledger -----------------------------------------------------------------
@transaction.atomic
def share_reservation_cost(
    actor: Membership, reservation: Reservation, *, member_ids: Iterable[uuid.UUID] | None = None
) -> Reservation:
    """Turn a reservation into a ledger expense split equally (tagged to the trip, so the trip's
    budget can read it back). `select_for_update` makes a double click create exactly one."""
    require(actor, Perm.EDIT_TRIPS)
    locked = Reservation.objects.select_for_update().select_related("trip").get(pk=reservation.pk)
    if locked.expense_id:
        raise Conflict("هزینه‌ی این رزرو قبلاً تقسیم شده", code="already_shared")
    if locked.amount <= 0:
        raise ValidationFailed("اول مبلغ رزرو را وارد کن", code="no_amount")
    ids = [str(m) for m in (member_ids or actor.circle.memberships.values_list("pk", flat=True))]
    expense = ledger.add_expense(
        actor,
        description=f"{locked.title} · {locked.trip.title}",
        amount=Money(locked.amount),
        split_input={"members": ids},
        category=_LEDGER_CATEGORY.get(Reservation.Kind(locked.kind), Category.OTHER),
        spent_on=locked.date or timezone.localdate(),
        tag=locked.trip.tag,
    )
    locked.expense = expense
    locked.save(update_fields=["expense"])
    publish(
        ReservationShared(
            circle_id=str(actor.circle_id),
            trip_id=str(locked.trip_id),
            title=locked.title,
            amount=locked.amount,
            actor_id=str(actor.pk),
            participant_ids=ids,
        )
    )
    return locked


# --- polls ----------------------------------------------------------------------------------
@transaction.atomic
def create_poll(
    actor: Membership, trip: Trip, *, question: str, options: list[str], multiple: bool = False
) -> Poll:
    require(actor, Perm.EDIT_TRIPS)
    labels = list(dict.fromkeys(o.strip() for o in options if o.strip()))
    if len(labels) < 2:
        raise ValidationFailed("حداقل دو گزینه لازم است", code="too_few_options")
    poll = Poll.objects.create(
        trip=trip, question=clean_name(question, field="سؤال"), multiple=multiple, created_by=actor
    )
    PollOption.objects.bulk_create(PollOption(poll=poll, label=lbl) for lbl in labels)
    publish(
        PollCreated(
            circle_id=str(trip.circle_id),
            trip_id=str(trip.pk),
            question=poll.question,
            actor_id=str(actor.pk),
            participant_ids=_others(actor),
        )
    )
    return poll


@transaction.atomic
def vote(actor: Membership, poll: Poll, option_ids: list[uuid.UUID]) -> Poll:
    """Replace the caller's votes in this poll (idempotent: same call twice = same state)."""
    require(actor, Perm.EDIT_TRIPS)
    locked = Poll.objects.select_for_update().get(pk=poll.pk)
    if locked.closed_at:
        raise Conflict("این نظرسنجی بسته شده", code="poll_closed")
    chosen = set(option_ids)
    if not locked.multiple and len(chosen) > 1:
        raise ValidationFailed("فقط یک گزینه می‌شود انتخاب کرد", code="single_choice")
    valid = set(locked.options.filter(pk__in=chosen).values_list("pk", flat=True))
    if valid != chosen:
        raise ValidationFailed("گزینه‌ی نامعتبر", code="bad_option")
    Vote.objects.filter(option__poll=locked, member=actor).delete()
    Vote.objects.bulk_create(Vote(option_id=o, member=actor) for o in chosen)
    return locked


def delete_poll(actor: Membership, poll: Poll) -> None:
    """Authors may retract their own poll; admins may remove any."""
    if poll.created_by_id != actor.pk:
        require(actor, Perm.MANAGE_TRIPS)
    else:
        require(actor, Perm.EDIT_TRIPS)
    poll.delete()


def close_poll(actor: Membership, poll: Poll) -> Poll:
    """The author or anyone allowed to manage trips may close a poll."""
    if poll.created_by_id != actor.pk:
        require(actor, Perm.MANAGE_TRIPS)
    elif actor.role == Membership.Role.VIEWER:
        raise PermissionDenied("اجازه‌ی این کار را نداری", code="forbidden:edit_trips")
    poll.closed_at = poll.closed_at or timezone.now()
    poll.save(update_fields=["closed_at"])
    return poll
