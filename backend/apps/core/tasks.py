from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .events import dispatch_pending
from .models import IdempotencyRecord


@shared_task(name="apps.core.tasks.dispatch_outbox")
def dispatch_outbox() -> int:
    return dispatch_pending()


@shared_task(name="apps.core.tasks.purge_idempotency")
def purge_idempotency(days: int = 30) -> int:
    """Keys only need to outlive a client's retry window (an offline queue holds them for days)."""
    deleted, _ = IdempotencyRecord.objects.filter(
        created_at__lt=timezone.now() - timedelta(days=days)
    ).delete()
    return deleted
