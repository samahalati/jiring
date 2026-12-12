"""Recurring expenses: define a bill once, the daily task books each due date exactly once."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.circles.models import Membership
from apps.circles.permissions import Perm, can, require
from apps.core.events import publish
from apps.core.exceptions import DomainError, NotFound, PermissionDenied, ValidationFailed
from apps.core.money import MAX_RIALS, Money
from apps.core.validation import clean_name

from . import schedule, services
from .events import RecurringPaused
from .models import Category, RecurringExpense, RecurringRun
from .splits import build_split

MAX_EVERY = {"day": 365, "week": 52, "month": 24}


def get(circle_id: uuid.UUID, recurring_id: uuid.UUID) -> RecurringExpense:
    try:
        return RecurringExpense.objects.get(pk=recurring_id, circle_id=circle_id)
    except RecurringExpense.DoesNotExist as exc:
        raise NotFound("هزینه‌ی تکرارشونده پیدا نشد", code="recurring_not_found") from exc


def _check(unit: str, every: int, calendar: str, amount: int) -> None:
    if unit not in schedule.UNITS or calendar not in schedule.CALENDARS:
        raise ValidationFailed("بازه‌ی تکرار نامعتبر است", code="invalid_schedule")
    if not 1 <= every <= MAX_EVERY[unit]:
        raise ValidationFailed("تعداد تکرار نامعتبر است", code="invalid_schedule")
    if not 0 < amount <= MAX_RIALS:
        raise ValidationFailed("مبلغ نامعتبر است", code="invalid_amount")


@transaction.atomic
def create(
    actor: Membership,
    *,
    description: str,
    amount: Money,
    first_due: date,
    unit: str,
    every: int = 1,
    calendar: str = "jalali",
    category: str = Category.BILLS,
    paid_by: uuid.UUID | None = None,
    split_kind: str = "equal",
    split_input: dict[str, Any] | None = None,
) -> RecurringExpense:
    require(actor, Perm.ADD_EXPENSE)
    _check(unit, every, calendar, amount.rials)
    split_input = split_input or {}
    shares = build_split(split_kind, split_input).compute(amount)  # validates the split now
    payer_id = paid_by or actor.pk
    services._ensure_members(actor, {payer_id, *shares})
    return RecurringExpense.objects.create(
        circle=actor.circle,
        description=clean_name(description, field="توضیح"),
        amount=amount.rials,
        category=category if category in Category.values else Category.BILLS,
        paid_by_id=payer_id,
        split_kind=split_kind,
        split_input=split_input,
        unit=unit,
        every=every,
        calendar=calendar,
        anchor_day=schedule.anchor_day(first_due, calendar),
        next_due=first_due,
        created_by=actor,
    )


def _guard(actor: Membership, rec: RecurringExpense) -> None:
    if actor.pk != rec.created_by_id and not can(actor, Perm.VOID_ANY_EXPENSE):
        raise PermissionDenied("فقط سازنده یا مدیر می‌تواند این هزینه را تغییر دهد")


@transaction.atomic
def set_active(actor: Membership, rec: RecurringExpense, active: bool) -> RecurringExpense:
    _guard(actor, rec)
    rec = RecurringExpense.objects.select_for_update().get(pk=rec.pk)
    rec.active, rec.paused_reason = active, ""
    if active and rec.next_due < timezone.localdate():
        # resuming must not back-fill the weeks it was paused: jump to the next future date
        rec.next_due = _first_after(rec, timezone.localdate())
    rec.save(update_fields=["active", "paused_reason", "next_due", "updated_at"])
    return rec


@transaction.atomic
def remove(actor: Membership, rec: RecurringExpense) -> None:
    """Stops future bookings. Expenses already generated stay (they are real money history)."""
    _guard(actor, rec)
    rec.delete()


def _advance(rec: RecurringExpense, due: date) -> date:
    return schedule.next_after(
        due, unit=rec.unit, every=rec.every, calendar=rec.calendar, anchor=rec.anchor_day
    )


def _first_after(rec: RecurringExpense, today: date) -> date:
    due = rec.next_due
    while due <= today:
        due = _advance(rec, due)
    return due


def _book(rec: RecurringExpense, due: date) -> None:
    expense = services.add_expense(
        rec.created_by,
        description=rec.description,
        amount=Money(rec.amount),
        paid_by={rec.paid_by_id: Money(rec.amount)},
        split_kind=rec.split_kind,
        split_input=rec.split_input,
        category=rec.category,
        spent_on=due,
        tag=rec.tag,
    )
    RecurringRun.objects.create(recurring=rec, due_on=due, expense=expense)


def _run_one(recurring_id: uuid.UUID, today: date) -> int:
    booked = 0
    with transaction.atomic():
        rec = (
            RecurringExpense.objects.select_for_update(skip_locked=True)
            .select_related("created_by", "circle")
            .filter(pk=recurring_id, active=True, next_due__lte=today)
            .first()
        )
        if rec is None:  # another worker has it, or it was paused meanwhile
            return 0
        while rec.next_due <= today and booked < schedule.MAX_CATCH_UP:
            try:
                with transaction.atomic():
                    _book(rec, rec.next_due)
            except (
                DomainError
            ) as exc:  # a member left, a role was downgraded...: don't retry forever
                rec.active, rec.paused_reason = False, str(exc)[:60]
                publish(
                    RecurringPaused(
                        circle_id=str(rec.circle_id),
                        recurring_id=str(rec.pk),
                        description=rec.description,
                        owner_id=str(rec.created_by_id),
                    )
                )
                break
            booked += 1
            rec.next_due = _advance(rec, rec.next_due)
        if rec.active and rec.next_due <= today:  # way behind: skip the rest, don't flood
            rec.next_due = _first_after(rec, today)
        rec.save(update_fields=["next_due", "active", "paused_reason", "updated_at"])
    return booked


def generate_due(today: date | None = None) -> int:
    """Book every occurrence due on or before `today`. Safe to run twice, or from two workers:
    the row lock serialises them and `one_run_per_due_date` is the final arbiter."""
    today = today or timezone.localdate()
    due_ids = RecurringExpense.objects.filter(active=True, next_due__lte=today).values_list(
        "pk", flat=True
    )
    return sum(_run_one(pk, today) for pk in list(due_ids))
