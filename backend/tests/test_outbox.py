import pytest

from apps.core import events
from apps.core.models import OutboxMessage

pytestmark = pytest.mark.django_db


def test_dispatch_runs_handlers_once_and_marks_processed() -> None:
    seen: list[dict] = []
    events._handlers["t.ok"] = [seen.append]
    OutboxMessage.objects.create(event_type="t.ok", payload={"a": 1})
    assert events.dispatch_pending() == 1
    assert events.dispatch_pending() == 0
    assert len(seen) == 1
    assert seen[0]["a"] == 1 and "event_id" in seen[0]


def test_failing_handler_is_retried_then_given_up() -> None:
    def boom(_: dict) -> None:
        raise RuntimeError("x")

    events._handlers["t.bad"] = [boom]
    msg = OutboxMessage.objects.create(event_type="t.bad", payload={})
    for _ in range(events.MAX_ATTEMPTS + 2):
        events.dispatch_pending()
    msg.refresh_from_db()
    assert msg.processed_at is None
    assert msg.attempts == events.MAX_ATTEMPTS
    assert "RuntimeError" in msg.last_error
