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


@shared_task(name="apps.ashpazi.tasks.run_import", rate_limit="30/m", time_limit=60)
def run_import(job_id: str) -> None:
    """Search or read one recipe page for a RecipeImport row (see services.run_import)."""
    services.run_import(job_id)
