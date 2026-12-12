from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    name = "apps.notifications"
    label = "notifications"

    def ready(self) -> None:
        from . import handlers, tasks  # noqa: F401  (outbox subscribers + Celery task)
