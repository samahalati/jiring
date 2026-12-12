from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import timedelta
from typing import Any

from django.db import transaction
from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.circles.models import Membership
from apps.core.exceptions import ValidationFailed

from . import push
from .models import Notification, PushSubscription

MAX_DEVICES = 10  # per user: bounds the fan-out of one notification
PUSH_WINDOW = timedelta(minutes=15)  # older unsent notifications are in-app only, never pushed late


def notify_members(
    member_ids: Iterable[str],
    *,
    event_id: str,
    kind: str,
    title: str,
    body: str = "",
    data: dict[str, Any] | None = None,
    exclude: str | None = None,
) -> None:
    """Fan a notification out to the *registered* users behind these memberships (guests have none).
    Re-delivery of the same event is harmless: the unique `dedupe_key` swallows duplicates."""
    ids = {m for m in member_ids if m != exclude}
    users = Membership.objects.filter(pk__in=ids, user__isnull=False).values_list(
        "user_id", flat=True
    )
    Notification.objects.bulk_create(
        (
            Notification(
                user_id=u,
                kind=kind,
                title=title,
                body=body,
                data=data or {},
                dedupe_key=f"{event_id}:{u}",
            )
            for u in users
        ),
        ignore_conflicts=True,
    )
    if push.get_sender() is not None:
        from .tasks import push_pending

        transaction.on_commit(push_pending.delay)


def for_user(user: User, *, unread_only: bool = False) -> QuerySet[Notification]:
    qs = Notification.objects.filter(user=user)
    return qs.filter(read_at__isnull=True) if unread_only else qs


def mark_read(user: User, ids: list[uuid.UUID] | None = None) -> int:
    qs = for_user(user, unread_only=True)
    return (qs.filter(pk__in=ids) if ids else qs).update(read_at=timezone.now())


# --- web push -----------------------------------------------------------------------------------
def subscribe_push(
    user: User, *, endpoint: str, p256dh: str, auth: str, user_agent: str = ""
) -> PushSubscription:
    """Register this device. A device that changes hands (log out, another user logs in) is
    re-assigned by endpoint, so the previous user stops receiving its pushes."""
    if not push.is_allowed_endpoint(endpoint):
        raise ValidationFailed("این آدرس اعلان پشتیبانی نمی‌شود", code="invalid_push_endpoint")
    sub, _ = PushSubscription.objects.update_or_create(
        endpoint=endpoint,
        defaults={"user": user, "p256dh": p256dh, "auth": auth, "user_agent": user_agent[:200]},
    )
    stale = PushSubscription.objects.filter(user=user).order_by("-created_at")[MAX_DEVICES:]
    PushSubscription.objects.filter(pk__in=[s.pk for s in stale]).delete()
    return sub


def unsubscribe_push(user: User, endpoint: str) -> int:
    deleted, _ = PushSubscription.objects.filter(user=user, endpoint=endpoint).delete()
    return deleted


def push_pending(limit: int = 200) -> int:
    """Send each fresh notification to its user's devices. Rows are *claimed* (pushed_at) before
    sending, so a retried or concurrent run never double-pushes; push is best-effort by design and
    the in-app bell stays the source of truth."""
    sender = push.get_sender()
    if sender is None:
        return 0
    with transaction.atomic():
        claimed = list(
            Notification.objects.select_for_update(skip_locked=True)
            .filter(pushed_at__isnull=True, created_at__gte=timezone.now() - PUSH_WINDOW)
            .order_by("created_at")[:limit]
        )
        Notification.objects.filter(pk__in=[n.pk for n in claimed]).update(pushed_at=timezone.now())
    sent = 0
    for n in claimed:
        payload = push.payload_for(n)
        for sub in PushSubscription.objects.filter(user_id=n.user_id):
            outcome = sender.send(sub, payload)
            if outcome == "gone":
                sub.delete()
            sent += outcome == "ok"
    return sent
