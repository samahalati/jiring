from typing import ClassVar

from django.db import models

from apps.core.models import TimeStampedModel, UUIDModel
from apps.ledger.models import Settlement


class Payment(UUIDModel, TimeStampedModel):
    class Status(models.TextChoices):
        INITIATED = "initiated", "Initiated"
        PAID = "paid", "Paid"
        FAILED = "failed", "Failed"

    settlement = models.ForeignKey(Settlement, on_delete=models.PROTECT, related_name="payments")
    gateway = models.CharField(max_length=16)
    authority = models.CharField(max_length=64, unique=True)
    amount = models.BigIntegerField(help_text="Rials")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.INITIATED)
    ref_id = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering: ClassVar = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.gateway}:{self.authority} ({self.status})"
