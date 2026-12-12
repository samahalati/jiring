from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.circles.models import Circle, Membership
from apps.core.models import TimeStampedModel, UUIDModel


class Category(models.TextChoices):
    FOOD = "food", "Food"
    TRANSPORT = "transport", "Transport"
    STAY = "stay", "Stay"
    SHOPPING = "shopping", "Shopping"
    BILLS = "bills", "Bills"
    FUN = "fun", "Fun"
    OTHER = "other", "Other"


class Expense(UUIDModel, TimeStampedModel):
    """Append-only: an expense is never edited or deleted. Fixing one *voids* it and creates a
    replacement (`replaces`), so history stays intact. Balances ignore voided rows."""

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="expenses")
    description = models.CharField(max_length=120)
    amount = models.BigIntegerField(help_text="Rials")
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.OTHER)
    spent_on = models.DateField(default=timezone.localdate)
    note = models.TextField(blank=True)
    tag = models.CharField(
        max_length=48,
        blank=True,
        db_index=True,
        help_text="Link to another module, e.g. trip:<uuid>",
    )
    created_by = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")
    split_kind = models.CharField(max_length=16)
    split_input = models.JSONField(default=dict)
    voided_at = models.DateTimeField(null=True, blank=True)
    replaces = models.OneToOneField(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="replaced_by"
    )

    class Meta:
        ordering: ClassVar = ["-spent_on", "-created_at"]
        indexes: ClassVar = [
            # serves the keyset page query (circle, then newest first) and the category filter
            models.Index(fields=["circle", "-spent_on", "-created_at", "-id"], name="exp_page_idx"),
            models.Index(fields=["circle", "category", "-spent_on"], name="exp_category_idx"),
        ]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="expense_amount_positive")
        ]

    def __str__(self) -> str:
        return f"{self.description} ({self.amount})"


class _Line(UUIDModel):
    member = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")
    amount = models.BigIntegerField(help_text="Rials")

    class Meta:
        abstract = True


class ExpensePayer(_Line):
    """Who actually paid (one or several people)."""

    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name="payers")

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["expense", "member"], name="uniq_payer"),
            models.CheckConstraint(condition=Q(amount__gt=0), name="payer_positive"),
        ]


class ExpenseShare(_Line):
    """Who owes what, materialised from the strategy so history is never rewritten."""

    expense = models.ForeignKey(Expense, on_delete=models.CASCADE, related_name="shares")

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["expense", "member"], name="uniq_share"),
            models.CheckConstraint(condition=Q(amount__gte=0), name="share_non_negative"),
        ]


class Settlement(UUIDModel, TimeStampedModel):
    """`sender` paid `receiver` outside the ledger (cash, card-to-card, gateway). Counts toward
    balances only once the receiver confirmed it."""

    class Method(models.TextChoices):
        CASH = "cash", "Cash"
        CARD = "card", "Card to card"
        GATEWAY = "gateway", "Payment gateway"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        CONFIRMED = "confirmed", "Confirmed"
        REJECTED = "rejected", "Rejected"

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="settlements")
    sender = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")
    receiver = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")
    amount = models.BigIntegerField(help_text="Rials")
    method = models.CharField(max_length=8, choices=Method.choices, default=Method.CASH)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    confirmed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering: ClassVar = ["-created_at"]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="settlement_positive"),
            models.CheckConstraint(condition=~Q(sender=F("receiver")), name="settlement_distinct"),
        ]

    def __str__(self) -> str:
        return f"{self.sender_id} -> {self.receiver_id}: {self.amount}"


class RecurringExpense(UUIDModel, TimeStampedModel):
    """A bill that repeats (rent, internet, a weekly grocery run). A daily Celery task turns each
    due date into an ordinary expense, exactly once (see `RecurringRun`)."""

    class Unit(models.TextChoices):
        DAY = "day", "Day"
        WEEK = "week", "Week"
        MONTH = "month", "Month"

    class Calendar(models.TextChoices):
        JALALI = "jalali", "Jalali"
        GREGORIAN = "gregorian", "Gregorian"

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="recurring")
    description = models.CharField(max_length=120)
    amount = models.BigIntegerField(help_text="Rials")
    category = models.CharField(max_length=12, choices=Category.choices, default=Category.BILLS)
    paid_by = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="+")
    split_kind = models.CharField(max_length=16, default="equal")
    split_input = models.JSONField(default=dict)
    unit = models.CharField(max_length=5, choices=Unit.choices, default=Unit.MONTH)
    every = models.PositiveSmallIntegerField(default=1)
    calendar = models.CharField(max_length=9, choices=Calendar.choices, default=Calendar.JALALI)
    anchor_day = models.PositiveSmallIntegerField(
        default=1, help_text="Day of month for monthly schedules"
    )
    next_due = models.DateField()
    active = models.BooleanField(default=True)
    paused_reason = models.CharField(max_length=60, blank=True)
    created_by = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering: ClassVar = ["next_due", "description"]
        indexes: ClassVar = [models.Index(fields=["active", "next_due"])]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(amount__gt=0), name="recurring_amount_ok"),
            models.CheckConstraint(condition=Q(every__gte=1), name="recurring_every_ok"),
        ]

    @property
    def tag(self) -> str:
        return f"recurring:{self.pk}"


class RecurringRun(UUIDModel):
    """One generated occurrence. The unique key is the arbiter: two workers (or a retried task)
    can never create the same due date twice."""

    recurring = models.ForeignKey(RecurringExpense, on_delete=models.CASCADE, related_name="runs")
    due_on = models.DateField()
    expense = models.OneToOneField(Expense, on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["recurring", "due_on"], name="one_run_per_due_date")
        ]


class Budget(UUIDModel, TimeStampedModel):
    """A monthly spending limit for one category of one circle (Jalali months)."""

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="budgets")
    category = models.CharField(max_length=12, choices=Category.choices)
    limit = models.BigIntegerField(help_text="Rials per Jalali month")
    created_by = models.ForeignKey(
        Membership, null=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["circle", "category"], name="one_budget_per_category"),
            models.CheckConstraint(condition=Q(limit__gt=0), name="budget_limit_positive"),
        ]


class BudgetAlert(UUIDModel, TimeStampedModel):
    """Budget X reached N percent in month M. The unique key is what makes it happen once."""

    budget = models.ForeignKey(Budget, on_delete=models.CASCADE, related_name="alerts")
    period = models.CharField(max_length=7, help_text="Jalali YYYY-MM")
    level = models.PositiveSmallIntegerField()

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["budget", "period", "level"], name="one_alert_per_level_and_month"
            )
        ]
