from django.apps import AppConfig


class AshpaziConfig(AppConfig):
    name = "apps.ashpazi"
    label = "ashpazi"

    def ready(self) -> None:
        from . import tasks  # noqa: F401  (register the Celery task)
