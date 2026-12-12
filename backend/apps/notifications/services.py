from __future__ import annotations

import uuid
from collections.abc import Iterable
from typing import Any

from django.db.models import QuerySet
from django.utils import timezone

from apps.accounts.models import User
from apps.circles.models import Membership

from .models import Notification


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


def for_user(user: User, *, unread_only: bool = False) -> QuerySet[Notification]:
    qs = Notification.objects.filter(user=user)
    return qs.filter(read_at__isnull=True) if unread_only else qs


def mark_read(user: User, ids: list[uuid.UUID] | None = None) -> int:
    qs = for_user(user, unread_only=True)
    return (qs.filter(pk__in=ids) if ids else qs).update(read_at=timezone.now())
