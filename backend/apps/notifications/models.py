from typing import ClassVar

from django.conf import settings
from django.db import models

from apps.core.models import TimeStampedModel, UUIDModel


class Notification(UUIDModel, TimeStampedModel):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=40)
    title = models.CharField(max_length=120)
    body = models.CharField(max_length=300, blank=True)
    data = models.JSONField(default=dict)
    read_at = models.DateTimeField(null=True, blank=True)
    dedupe_key = models.CharField(max_length=120)  # event_id:user -> consumers are idempotent
    pushed_at = models.DateTimeField(
        null=True, blank=True
    )  # claimed by the push relay (at-most-once)

    class Meta:
        ordering: ClassVar = ["-created_at"]
        indexes: ClassVar = [models.Index(fields=["user", "read_at"])]
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["user", "dedupe_key"], name="uniq_notification")
        ]

    def __str__(self) -> str:
        return f"{self.kind}: {self.title}"


class PushSubscription(UUIDModel, TimeStampedModel):
    """One browser/device that opted in to Web Push. `endpoint` is the push service URL the server
    POSTs to, so it is restricted to known push services (see `push.is_allowed_endpoint`)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="push_subscriptions"
    )
    endpoint = models.URLField(max_length=500, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    user_agent = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering: ClassVar = ["-created_at"]
