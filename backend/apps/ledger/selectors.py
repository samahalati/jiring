"""Read side of the ledger. Balances are *derived* on read (never stored), so they cannot drift."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from itertools import batched
from typing import Any

from django.db.models import Count, Exists, OuterRef, Q, QuerySet, Sum

from apps.circles.models import Circle
from apps.core.exceptions import NotFound
from apps.core.money import Money

from . import budgets
from .cache import revisioned
from .models import Budget, Expense, ExpensePayer, ExpenseShare, RecurringExpense, Settlement
from .settlement import Transfer, plan


@dataclass(frozen=True)
class ExpenseFilter:
    category: str | None = None
    member: uuid.UUID | None = None
    date_from: date | None = None
    date_to: date | None = None
    q: str | None = None
    tag: str | None = None
    include_voided: bool = False


def expenses(circle: Circle, f: ExpenseFilter = ExpenseFilter()) -> QuerySet[Expense]:
    qs = Expense.objects.filter(circle=circle).prefetch_related("payers", "shares")
    if not f.include_voided:
        qs = qs.filter(voided_at__isnull=True)
    if f.category:
        qs = qs.filter(category=f.category)
    if f.member:  # EXISTS (not JOIN+DISTINCT): keeps paging and ordering index-friendly
        involved = Exists(ExpensePayer.objects.filter(expense=OuterRef("pk"), member_id=f.member))
        shared = Exists(ExpenseShare.objects.filter(expense=OuterRef("pk"), member_id=f.member))
        qs = qs.filter(involved | shared)
    if f.date_from:
        qs = qs.filter(spent_on__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(spent_on__lte=f.date_to)
    if f.q:
        qs = qs.filter(description__icontains=f.q)
    if f.tag:
        qs = qs.filter(tag=f.tag)
    return qs


def spent_with_tag(circle: Circle, tag: str) -> int:
    """Total of live expenses carrying `tag` (how other modules read their ledger footprint)."""
    live = Expense.objects.filter(circle=circle, tag=tag, voided_at__isnull=True)
    return live.aggregate(t=Sum("amount"))["t"] or 0


def export_rows(circle: Circle, chunk: int = 2000) -> Iterator[tuple[Any, ...]]:
    """Live expenses as flat rows + their payer/participant ids, streamed in constant memory.
    Two bulk queries per chunk instead of ORM objects and per-row lookups (~10x faster)."""
    rows = (
        Expense.objects.filter(circle=circle, voided_at__isnull=True)
        .order_by("-spent_on", "-created_at", "-id")
        .values_list("id", "spent_on", "description", "category", "amount")
        .iterator(chunk_size=chunk)
    )
    for batch in batched(rows, chunk):
        ids = [r[0] for r in batch]
        payers: defaultdict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        shares: defaultdict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
        for model, into in ((ExpensePayer, payers), (ExpenseShare, shares)):
            for e, m in model.objects.filter(expense_id__in=ids).values_list(
                "expense_id", "member_id"
            ):
                into[e].append(m)
        for pk, *rest in batch:
            yield (*rest, payers[pk], shares[pk])


def paid_with_tag(circle: Circle, tag: str) -> list[dict[str, Any]]:
    """Who actually paid for the expenses carrying `tag` (rows: member, total), biggest first."""
    live = ExpensePayer.objects.filter(
        expense__circle=circle, expense__tag=tag, expense__voided_at__isnull=True
    )
    return _rows(_sum_by_member(live))


def get_expense(circle: Circle, expense_id: uuid.UUID) -> Expense:
    try:
        return expenses(circle, ExpenseFilter(include_voided=True)).get(pk=expense_id)
    except Expense.DoesNotExist as exc:
        raise NotFound("هزینه پیدا نشد", code="expense_not_found") from exc


def get_settlement(circle: Circle, settlement_id: uuid.UUID) -> Settlement:
    try:
        return Settlement.objects.select_related("circle").get(circle=circle, pk=settlement_id)
    except Settlement.DoesNotExist as exc:
        raise NotFound("تسویه پیدا نشد", code="settlement_not_found") from exc


def _sum_by_member(
    qs: QuerySet[Any], field: str = "member_id", amount: str = "amount"
) -> dict[uuid.UUID, int]:
    return {r[field]: r["t"] for r in qs.values(field).annotate(t=Sum(amount))}


def _rows(totals: dict[uuid.UUID, int]) -> list[dict[str, Any]]:
    return [{"member": m, "total": t} for m, t in sorted(totals.items(), key=lambda kv: -kv[1])]


@revisioned
def balances(circle: Circle) -> dict[uuid.UUID, Money]:
    """net = paid - owed + settlements sent - received (positive: the group owes you)."""
    live = Q(expense__circle=circle, expense__voided_at__isnull=True)
    paid = _sum_by_member(ExpensePayer.objects.filter(live))
    owed = _sum_by_member(ExpenseShare.objects.filter(live))
    ok = Settlement.objects.filter(circle=circle, status=Settlement.Status.CONFIRMED)
    sent = _sum_by_member(ok, "sender_id")
    received = _sum_by_member(ok, "receiver_id")
    members = circle.memberships.values_list("id", flat=True)
    return {
        m: Money(paid.get(m, 0) - owed.get(m, 0) + sent.get(m, 0) - received.get(m, 0))
        for m in members
    }


def settlement_plan(circle: Circle) -> list[Transfer[uuid.UUID]]:
    return plan(balances(circle))


@revisioned
def spending_summary(circle: Circle) -> dict[str, Any]:
    live = expenses(circle).order_by()
    by_category = sorted(
        live.values("category").annotate(total=Sum("amount"), n=Count("id")),
        key=lambda r: -r["total"],
    )  # the grand total and the count are sums of these rows: no second and third scan
    return {
        "total": sum(r["total"] for r in by_category),
        "count": sum(r["n"] for r in by_category),
        "by_category": by_category,
        "by_member_paid": _rows(
            _sum_by_member(
                ExpensePayer.objects.filter(expense__circle=circle, expense__voided_at__isnull=True)
            )
        ),
        "by_member_owed": _rows(
            _sum_by_member(
                ExpenseShare.objects.filter(expense__circle=circle, expense__voided_at__isnull=True)
            )
        ),
    }


def recurring_of(circle: Circle) -> QuerySet[RecurringExpense]:
    return RecurringExpense.objects.filter(circle=circle)


def spent_in(circle: Circle, category: str, first: date, last: date) -> int:
    live = expenses(circle).order_by()
    total = live.filter(category=category, spent_on__range=(first, last)).aggregate(t=Sum("amount"))
    return total["t"] or 0


def budget_status(circle: Circle, today: date) -> dict[str, Any]:
    """This Jalali month's spending against every budget of the circle (two queries)."""
    first, last, period = budgets.jalali_month(today)
    limits = list(Budget.objects.filter(circle=circle).order_by("category"))
    spent = {
        r["category"]: r["t"]
        for r in expenses(circle)
        .order_by()
        .filter(spent_on__range=(first, last), category__in=[b.category for b in limits])
        .values("category")
        .annotate(t=Sum("amount"))
    }
    rows = [
        {
            "category": b.category,
            "limit": b.limit,
            "spent": spent.get(b.category, 0),
            "percent": budgets.percent(spent.get(b.category, 0), b.limit),
            "state": budgets.state(spent.get(b.category, 0), b.limit),
        }
        for b in limits
    ]
    return {"period": period, "start": first, "end": last, "rows": rows}
