from celery import shared_task

from . import services


@shared_task(name="apps.notifications.tasks.push_pending")
def push_pending() -> int:
    return services.push_pending()
