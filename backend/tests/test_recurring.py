from datetime import date, timedelta

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.exceptions import PermissionDenied, ValidationFailed
from apps.core.models import OutboxMessage
from apps.core.money import Money
from apps.ledger import recurring, schedule
from apps.ledger.models import Expense, RecurringExpense, RecurringRun
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def ids(*ms):
    return [str(m.pk) for m in ms]


@pytest.fixture
def duo(user):
    circle = circles.create_circle(owner=user, name="خانه")
    ali = Membership.objects.get(circle=circle, user=user)
    sara = Membership.objects.create(circle=circle, user=UserFactory())
    return ali, sara


def make(ali, sara, first, **kw):
    kw = {"unit": "month", "calendar": "gregorian", **kw}
    return recurring.create(
        ali, description="اجاره", amount=Money(6_000_000), first_due=first,
        split_input={"members": ids(ali, sara)}, **kw,
    )  # fmt: skip


# --- pure schedule math ----------------------------------------------------------------------
def test_jalali_month_clamps_and_keeps_anchor() -> None:
    first = date(2025, 3, 21) + timedelta(days=30)  # 31 Farvardin 1404
    dates = schedule.upcoming(first, 8, unit="month", every=1, calendar="jalali", anchor=31)
    parts = [schedule.month_parts(d, "jalali") for d in dates]
    assert parts[0] == (1404, 1, 31)
    assert parts[6][1:] == (7, 30)  # Mehr has 30 days -> clamps
    assert [p[1] for p in parts] == [1, 2, 3, 4, 5, 6, 7, 8]
    assert parts[1][2] == 31 and parts[7][2] == 30


def test_gregorian_month_end_and_leap_year() -> None:
    d = schedule.upcoming(
        date(2024, 1, 31), 3, unit="month", every=1, calendar="gregorian", anchor=31
    )
    assert d == [date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 31)]


def test_every_n_days_weeks_and_year_rollover() -> None:
    assert schedule.next_after(
        date(2025, 1, 1), unit="day", every=10, calendar="jalali", anchor=1
    ) == date(2025, 1, 11)
    assert schedule.next_after(
        date(2025, 1, 1), unit="week", every=2, calendar="jalali", anchor=1
    ) == date(2025, 1, 15)
    assert schedule.next_after(
        date(2025, 11, 30), unit="month", every=3, calendar="gregorian", anchor=30
    ) == date(2026, 2, 28)


def test_jalali_esfand_leap() -> None:
    # Esfand 1403 has 30 days (leap), Esfand 1404 has 29
    assert schedule._jalali_length(1403, 12) == 30
    assert schedule._jalali_length(1404, 12) == 29


# --- generation ------------------------------------------------------------------------------
def test_generates_once_and_is_idempotent(duo) -> None:
    ali, sara = duo
    today = date(2026, 5, 10)
    rec = make(ali, sara, today)
    assert recurring.generate_due(today) == 1
    assert recurring.generate_due(today) == 0  # re-run: nothing more
    exp = Expense.objects.get(tag=rec.tag)
    assert (exp.amount, exp.spent_on, exp.created_by) == (6_000_000, today, ali)
    rec.refresh_from_db()
    assert rec.next_due == date(2026, 6, 10)


def test_unique_run_key_is_the_final_arbiter(duo) -> None:
    ali, sara = duo
    rec = make(ali, sara, date(2026, 5, 10))
    recurring.generate_due(date(2026, 5, 10))
    run = RecurringRun.objects.get()
    other = Expense.objects.get()
    with pytest.raises(IntegrityError), transaction.atomic():
        RecurringRun.objects.create(recurring=rec, due_on=run.due_on, expense=other)


def test_catches_up_missed_days_and_never_floods(duo) -> None:
    ali, sara = duo
    rec = make(ali, sara, date(2026, 1, 1), unit="day", every=1)
    n = recurring.generate_due(date(2026, 1, 3))
    assert n == 3
    rec.refresh_from_db()
    assert rec.next_due == date(2026, 1, 4)
    # a year of downtime: capped, then fast-forwarded past today
    n = recurring.generate_due(date(2027, 1, 1))
    assert n == schedule.MAX_CATCH_UP
    rec.refresh_from_db()
    assert rec.next_due > date(2027, 1, 1)


def test_future_and_paused_are_not_booked(duo) -> None:
    ali, sara = duo
    rec = make(ali, sara, date(2026, 6, 1))
    assert recurring.generate_due(date(2026, 5, 31)) == 0
    recurring.set_active(ali, rec, False)
    assert recurring.generate_due(date(2026, 6, 5)) == 0
    assert Expense.objects.count() == 0


def test_resume_does_not_backfill(duo) -> None:
    ali, sara = duo
    rec = make(ali, sara, date(2020, 1, 1), unit="week")
    recurring.set_active(ali, rec, False)
    rec = recurring.set_active(ali, rec, True)
    assert rec.next_due >= date.today()
    assert recurring.generate_due(date.today() - timedelta(days=1)) == 0


def test_pauses_and_notifies_when_it_can_no_longer_book(duo) -> None:
    ali, sara = duo
    rec = make(ali, sara, date(2026, 5, 10))
    sara.delete()  # the member the split relies on is gone
    assert recurring.generate_due(date(2026, 5, 10)) == 0
    rec.refresh_from_db()
    assert not rec.active and rec.paused_reason
    assert OutboxMessage.objects.filter(event_type="ledger.recurring_paused").exists()
    assert recurring.generate_due(date(2026, 5, 11)) == 0  # not retried forever


# --- rules -----------------------------------------------------------------------------------
def test_validation_and_rbac(duo) -> None:
    ali, sara = duo
    with pytest.raises(ValidationFailed):
        make(ali, sara, date(2026, 5, 1), every=0)
    with pytest.raises(ValidationFailed):
        make(ali, sara, date(2026, 5, 1), unit="year")
    with pytest.raises(ValidationFailed):  # a stranger in the split
        recurring.create(ali, description="x", amount=Money(10), first_due=date(2026, 5, 1),
                         unit="day", split_input={"members": [str(Membership.objects.create(circle=circles.create_circle(owner=UserFactory(), name="y"), user=UserFactory()).pk)]})  # fmt: skip
    viewer = Membership.objects.create(circle=ali.circle, user=UserFactory(), role="viewer")
    with pytest.raises(PermissionDenied):
        make(viewer, sara, date(2026, 5, 1))
    rec = make(ali, sara, date(2026, 5, 1))
    with pytest.raises(PermissionDenied):  # a plain member can't touch someone else's
        recurring.remove(sara, rec)
    recurring.remove(ali, rec)
    assert not RecurringExpense.objects.exists()


def test_api_roundtrip_and_isolation(api, user, duo) -> None:
    ali, sara = duo
    url = reverse("recurring-list", args=[ali.circle_id])
    body = {
        "description": "اینترنت", "amount": 900_000, "first_due": "2026-05-01", "unit": "month",
        "calendar": "jalali", "split": {"members": ids(ali, sara)},
    }  # fmt: skip
    r = api.post(url, body, format="json")
    assert r.status_code == 201, r.content
    assert len(r.json()["upcoming"]) == 4
    assert len(api.get(url).json()) == 1
    rid = r.json()["id"]
    detail = reverse("recurring-detail", args=[ali.circle_id, rid])
    assert api.patch(detail, {"active": False}, format="json").json()["active"] is False
    assert api.patch(detail, {}, format="json").status_code == 400
    stranger = api.__class__()
    stranger.force_authenticate(UserFactory())
    assert stranger.get(url).status_code == 404
    assert api.delete(detail).status_code == 204
