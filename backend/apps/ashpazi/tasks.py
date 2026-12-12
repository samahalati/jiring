from celery import shared_task

from . import providers, services


@shared_task(
    name="apps.ashpazi.tasks.refresh_prices",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def refresh_prices() -> int:
    """Pull the configured feed and append the prices that changed. Safe to run twice."""
    provider = providers.get_provider()
    return services.record_prices(provider.fetch(), source=provider.name) if provider else 0
