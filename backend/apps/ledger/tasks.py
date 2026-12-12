from celery import shared_task

from . import recurring


@shared_task(name="apps.ledger.tasks.book_recurring_expenses")
def book_recurring_expenses() -> int:
    """Daily: turn every due recurring expense into a real one. Idempotent."""
    return recurring.generate_due()
