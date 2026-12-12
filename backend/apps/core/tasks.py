from celery import shared_task

from .events import dispatch_pending


@shared_task(name="apps.core.tasks.dispatch_outbox")
def dispatch_outbox() -> int:
    return dispatch_pending()
