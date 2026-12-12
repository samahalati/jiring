"""Read-model cache keyed by a per-circle revision.

Every write bumps the revision (signal below), so old entries are simply never read again and
expire by TTL: no key enumeration, no manual invalidation in services, no stale reads.
The bump happens twice - immediately (single-process correctness) and on commit (so a concurrent
reader cannot re-cache pre-commit data under the new revision).
"""

from __future__ import annotations

import functools
import uuid
from collections.abc import Callable
from typing import Any

from django.core.cache import cache
from django.db import transaction
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.circles.models import Circle

from .models import Expense, Settlement

TTL = 60 * 10


def _rev_key(circle_id: uuid.UUID) -> str:
    return f"ledger:rev:{circle_id}"


def bump(circle_id: uuid.UUID) -> None:
    cache.set(_rev_key(circle_id), uuid.uuid4().hex, TTL * 6)


def revisioned[T](fn: Callable[[Circle], T]) -> Callable[[Circle], T]:
    """Cache `fn(circle)` under the circle's current revision."""

    @functools.wraps(fn)
    def wrapper(circle: Circle) -> T:
        rev = cache.get(_rev_key(circle.pk))
        if rev is None:
            bump(circle.pk)
            rev = cache.get(_rev_key(circle.pk))
        key = f"ledger:{fn.__name__}:{circle.pk}:{rev}"
        hit: Any = cache.get(key)
        if hit is None:
            hit = fn(circle)
            cache.set(key, hit, TTL)
        return hit  # type: ignore[no-any-return]

    return wrapper


@receiver(post_save, sender=Expense)
@receiver(post_save, sender=Settlement)
def _invalidate(sender: type, instance: Expense | Settlement, **_: Any) -> None:
    bump(instance.circle_id)
    transaction.on_commit(lambda: bump(instance.circle_id))
