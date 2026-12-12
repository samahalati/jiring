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
