"""Ledger use-cases. All atomic; every invariant is checked here *and* backed by DB constraints."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Mapping
from datetime import date
from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.circles.models import Membership
from apps.circles.permissions import Perm, can, require
from apps.core.events import publish
from apps.core.exceptions import Conflict, NotFound, PermissionDenied, ValidationFailed
from apps.core.money import MAX_RIALS, Money
from apps.core.validation import clean_name

from . import budgets, selectors
from .events import (
    BudgetThresholdReached,
    ExpenseAdded,
    ExpenseVoided,
    SettlementConfirmed,
    SettlementRecorded,
)
from .models import (
    Budget,
    BudgetAlert,
    Category,
    Expense,
    ExpensePayer,
    ExpenseShare,
    Settlement,
)
from .splits import SplitStrategy, build_split


def _ensure_members(actor: Membership, ids: set[uuid.UUID]) -> None:
    known = set(actor.circle.memberships.filter(pk__in=ids).values_list("pk", flat=True))
    if missing := ids - known:
        raise ValidationFailed(f"{len(missing)} عضو در این حلقه نیستند", code="unknown_member")


def _can_modify(actor: Membership, owner_id: uuid.UUID) -> bool:
    return actor.pk == owner_id or can(actor, Perm.VOID_ANY_EXPENSE)


@transaction.atomic
def add_expense(
    actor: Membership,
    *,
    description: str,
    amount: Money,
    paid_by: Mapping[uuid.UUID, Money] | None = None,
    split_kind: str = "equal",
    split_input: dict[str, Any] | None = None,
    category: str = Category.OTHER,
    spent_on: date | None = None,
    note: str = "",
    tag: str = "",
    replaces: Expense | None = None,
) -> Expense:
    require(actor, Perm.ADD_EXPENSE)
    if not 0 < amount.rials <= MAX_RIALS:
        raise ValidationFailed("مبلغ نامعتبر است", code="invalid_amount")
    paid_by = paid_by or {actor.pk: amount}
    if sum(p.rials for p in paid_by.values()) != amount.rials or any(
        p.rials <= 0 for p in paid_by.values()
    ):
        raise ValidationFailed("مجموع پرداخت‌ها با مبلغ کل برابر نیست", code="payers_mismatch")
    split_input = split_input or {}
    strategy: SplitStrategy = build_split(split_kind, split_input)
    shares = strategy.compute(amount)
    _ensure_members(actor, set(paid_by) | set(shares))

    expense = Expense.objects.create(
        circle=actor.circle,
        description=clean_name(description, field="توضیح"),
        amount=amount.rials,
        category=category if category in Category.values else Category.OTHER,
        spent_on=spent_on or timezone.localdate(),
        note=note.strip(),
        tag=tag,
        created_by=actor,
        split_kind=split_kind,
        split_input=split_input,
        replaces=replaces,
    )
    ExpensePayer.objects.bulk_create(
        ExpensePayer(expense=expense, member_id=m, amount=a.rials) for m, a in paid_by.items()
    )
    ExpenseShare.objects.bulk_create(
        ExpenseShare(expense=expense, member_id=m, amount=a.rials) for m, a in shares.items()
    )
    publish(
        ExpenseAdded(
            circle_id=str(actor.circle_id),
            expense_id=str(expense.pk),
            description=expense.description,
            amount=expense.amount,
            actor_id=str(actor.pk),
            participant_ids=[str(m) for m in {*paid_by, *shares}],
        )
    )
    _check_budget(expense)
    return expense


# --- budgets ----------------------------------------------------------------------------------
def set_budget(actor: Membership, *, category: str, limit: Money) -> Budget:
    """Upsert the monthly limit of one category (unique (circle, category) keeps it idempotent)."""
    require(actor, Perm.MANAGE_BUDGETS)
    if category not in Category.values:
        raise ValidationFailed("دسته نامعتبر است", code="invalid_category")
    if not 0 < limit.rials <= MAX_RIALS:
        raise ValidationFailed("سقف بودجه نامعتبر است", code="invalid_amount")
    budget, _ = Budget.objects.update_or_create(
        circle=actor.circle,
        category=category,
        defaults={"limit": limit.rials, "created_by": actor},
    )
    return budget


def remove_budget(actor: Membership, *, category: str) -> None:
    require(actor, Perm.MANAGE_BUDGETS)
    Budget.objects.filter(circle=actor.circle, category=category).delete()


def _check_budget(expense: Expense) -> None:
    """Alert once per (budget, Jalali month, level). The budget row is locked so concurrent
    expenses are checked one after the other: the later one sees the earlier one's amount, so a
    threshold crossed by their *sum* is never missed, and the unique key never double-fires."""
    budget = (
        Budget.objects.select_for_update()
        .filter(circle_id=expense.circle_id, category=expense.category)
        .first()
    )
    if budget is None:
        return
    first, last, period = budgets.jalali_month(expense.spent_on)
    spent = selectors.spent_in(expense.circle, expense.category, first, last)
    fresh = []
    for level in budgets.levels_reached(spent, budget.limit):
        _, created = BudgetAlert.objects.get_or_create(budget=budget, period=period, level=level)
        if created:
            fresh.append(level)
    if fresh:  # one notification, for the highest level newly reached
        publish(
            BudgetThresholdReached(
                circle_id=str(expense.circle_id),
                category=expense.category,
                level=max(fresh),
                spent=spent,
                limit=budget.limit,
                period=period,
                participant_ids=[
                    str(m) for m in expense.circle.memberships.values_list("pk", flat=True)
                ],
            )
        )


def _stale(locked: Expense) -> Conflict:
    """Expenses are append-only, so an expense's id *is* its version: if it was voided, someone
    else changed it first, and `replaced_by` points at what it became (null = deleted)."""
    successor = Expense.objects.filter(replaces=locked).values_list("pk", flat=True).first()
    return Conflict(
        "این هزینه در این فاصله تغییر کرده است",
        code="expense_stale",
        details={"replaced_by": str(successor) if successor else None},
    )


@transaction.atomic
def void_expense(actor: Membership, expense: Expense, *, strict: bool = False) -> Expense:
    """Void is idempotent. `strict` (a queued, possibly stale delete) additionally refuses to
    silently delete when the expense was *replaced* by someone else's edit meanwhile."""
    if not _can_modify(actor, expense.created_by_id):
        raise PermissionDenied("فقط ثبت‌کننده یا مدیر می‌تواند هزینه را باطل کند")
    locked = Expense.objects.select_for_update().get(pk=expense.pk)
    if locked.voided_at:
        if strict and Expense.objects.filter(replaces=locked).exists():
            raise _stale(locked)
        return locked  # idempotent
    locked.voided_at = timezone.now()
    locked.save(update_fields=["voided_at", "updated_at"])
    people = {
        *locked.payers.values_list("member_id", flat=True),
        *locked.shares.values_list("member_id", flat=True),
    }
    publish(
        ExpenseVoided(
            circle_id=str(actor.circle_id),
            expense_id=str(locked.pk),
            description=locked.description,
            actor_id=str(actor.pk),
            participant_ids=[str(m) for m in people],
        )
    )
    return locked


@transaction.atomic
def edit_expense(actor: Membership, expense: Expense, **fields: object) -> Expense:
    """Edit = void the old row + create a replacement linked to it (append-only history). Editing
    something that is no longer current is a conflict, never a second replacement."""
    if not _can_modify(actor, expense.created_by_id):
        raise PermissionDenied("فقط ثبت‌کننده یا مدیر می‌تواند هزینه را ویرایش کند")
    current = Expense.objects.select_for_update().get(pk=expense.pk)
    if current.voided_at:
        raise _stale(current)
    old = void_expense(actor, current)
    base = {
        "description": old.description,
        "amount": Money(old.amount),
        "paid_by": {p.member_id: Money(p.amount) for p in old.payers.all()},
        "split_kind": old.split_kind,
        "split_input": old.split_input,
        "category": old.category,
        "spent_on": old.spent_on,
        "note": old.note,
        "tag": old.tag,  # an edited trip expense must stay on its trip
    }
    merged = {**base, **fields}
    if "paid_by" not in fields and merged["amount"] != base["amount"]:
        if len(base["paid_by"]) != 1:  # who pays what is ambiguous: make the client say it
            raise ValidationFailed(
                "با تغییر مبلغ، سهم هر پرداخت‌کننده را مشخص کنید", code="payers_required"
            )
        merged["paid_by"] = {next(iter(base["paid_by"])): merged["amount"]}
    return add_expense(actor, replaces=old, **merged)


@transaction.atomic
def record_settlement(
    actor: Membership,
    *,
    sender_id: uuid.UUID,
    receiver_id: uuid.UUID,
    amount: Money,
    method: str = Settlement.Method.CASH,
) -> Settlement:
    if not 0 < amount.rials <= MAX_RIALS or sender_id == receiver_id:
        raise ValidationFailed("تسویه نامعتبر است", code="invalid_settlement")
    require(actor, Perm.RECORD_SETTLEMENT)
    if actor.pk not in (sender_id, receiver_id) and not can(actor, Perm.MANAGE_SETTLEMENTS):
        raise PermissionDenied("فقط طرفین تسویه یا مدیر می‌توانند آن را ثبت کنند")
    _ensure_members(actor, {sender_id, receiver_id})
    settlement = Settlement.objects.create(
        circle=actor.circle,
        sender_id=sender_id,
        receiver_id=receiver_id,
        amount=amount.rials,
        method=method if method in Settlement.Method.values else Settlement.Method.CASH,
    )
    publish(
        SettlementRecorded(
            circle_id=str(actor.circle_id),
            settlement_id=str(settlement.pk),
            sender_id=str(sender_id),
            receiver_id=str(receiver_id),
            amount=amount.rials,
        )
    )
    if actor.pk == receiver_id:  # the receiver saying "yes, I got it" needs no second step
        return confirm_settlement(actor, settlement)
    return settlement


def _confirm(settlement: Settlement, allowed: Callable[[Settlement], bool]) -> Settlement:
    locked = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if locked.status == Settlement.Status.CONFIRMED:
        return locked  # idempotent
    if locked.status != Settlement.Status.PENDING:
        raise NotFound("این تسویه دیگر قابل تأیید نیست", code="settlement_closed")
    if not allowed(locked):
        raise PermissionDenied("فقط دریافت‌کننده می‌تواند تأیید کند")
    locked.status, locked.confirmed_at = Settlement.Status.CONFIRMED, timezone.now()
    locked.save(update_fields=["status", "confirmed_at", "updated_at"])
    publish(
        SettlementConfirmed(
            circle_id=str(locked.circle_id),
            settlement_id=str(locked.pk),
            sender_id=str(locked.sender_id),
            receiver_id=str(locked.receiver_id),
            amount=locked.amount,
        )
    )
    return locked


@transaction.atomic
def confirm_settlement(actor: Membership, settlement: Settlement) -> Settlement:
    """Only the receiver (or an owner) can say "yes, I got the money"."""
    return _confirm(
        settlement, lambda s: actor.pk == s.receiver_id or can(actor, Perm.MANAGE_SETTLEMENTS)
    )


@transaction.atomic
def confirm_verified_payment(settlement: Settlement) -> Settlement:
    """For a gateway payment the bank already verified: no human confirmation needed."""
    return _confirm(settlement, lambda _s: True)


@transaction.atomic
def reject_settlement(actor: Membership, settlement: Settlement) -> Settlement:
    locked = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if locked.status != Settlement.Status.PENDING:
        raise NotFound("این تسویه دیگر قابل رد نیست", code="settlement_closed")
    if actor.pk not in (locked.receiver_id, locked.sender_id) and not can(
        actor, Perm.MANAGE_SETTLEMENTS
    ):
        raise PermissionDenied("فقط طرفین تسویه می‌توانند آن را رد کنند")
    locked.status = Settlement.Status.REJECTED
    locked.save(update_fields=["status", "updated_at"])
    return locked


def suggested_plan(actor: Membership) -> list[dict[str, Any]]:
    return [
        {"sender": t.sender, "receiver": t.receiver, "amount": t.amount.rials}
        for t in selectors.settlement_plan(actor.circle)
    ]
