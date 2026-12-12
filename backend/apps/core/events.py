"""Domain events + outbox relay.

Usage:
    @dataclass(frozen=True)
    class CircleCreated(DomainEvent):
        type = "circles.circle_created"
        circle_id: str

    publish(CircleCreated(circle_id=str(c.id)))        # inside the service's transaction
    @subscribe(CircleCreated.type)
    def welcome(payload: dict) -> None: ...             # must be idempotent
"""

from __future__ import annotations

import logging
from collections import defaultdict
from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Any, ClassVar

from django.db import transaction
from django.utils import timezone

from .models import OutboxMessage

log = logging.getLogger(__name__)
Handler = Callable[[dict[str, Any]], None]
_handlers: dict[str, list[Handler]] = defaultdict(list)
MAX_ATTEMPTS = 5


@dataclass(frozen=True)
class DomainEvent:
    type: ClassVar[str]


def publish(event: DomainEvent) -> OutboxMessage:
    return OutboxMessage.objects.create(event_type=event.type, payload=asdict(event))


def subscribe(event_type: str) -> Callable[[Handler], Handler]:
    def register(fn: Handler) -> Handler:
        _handlers[event_type].append(fn)
        return fn

    return register


def dispatch_pending(batch_size: int = 100) -> int:
    """Relay unprocessed messages to their handlers. Safe to run concurrently
    (`skip_locked`); a failing handler is retried up to MAX_ATTEMPTS times."""
    done = 0
    with transaction.atomic():
        pending = (
            OutboxMessage.objects.select_for_update(skip_locked=True)
            .filter(processed_at__isnull=True, attempts__lt=MAX_ATTEMPTS)
            .order_by("created_at")[:batch_size]
        )
        for msg in pending:
            try:
                for handler in _handlers.get(msg.event_type, []):
                    handler({**msg.payload, "event_id": str(msg.id)})
            except Exception as exc:
                log.exception("outbox handler failed for %s", msg.id)
                msg.attempts += 1
                msg.last_error = repr(exc)[:2000]
            else:
                msg.processed_at = timezone.now()
                done += 1
            msg.save(update_fields=["processed_at", "attempts", "last_error"])
    return done
