import uuid
from typing import ClassVar

from django.db import models


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class UUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class OutboxMessage(models.Model):  # noqa: DJ008 - technical record, never shown to users
    """Transactional outbox: events are written in the same DB transaction as the change
    that caused them, then relayed to handlers by `dispatch_outbox` (at-least-once)."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_type = models.CharField(max_length=120)
    payload = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    last_error = models.TextField(blank=True)

    class Meta:
        indexes: ClassVar = [models.Index(fields=["processed_at", "created_at"])]
        ordering: ClassVar = ["created_at"]


class IdempotencyRecord(models.Model):  # noqa: DJ008 - technical record
    """Remembers the response of a write so a retried request (flaky mobile network) is a no-op."""

    key = models.CharField(max_length=100)
    scope = models.CharField(max_length=200)  # user + method + path
    status = models.PositiveSmallIntegerField(null=True)
    body = models.JSONField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints: ClassVar = [models.UniqueConstraint(fields=["key", "scope"], name="uniq_idem")]
