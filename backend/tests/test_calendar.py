import datetime as dt

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.exceptions import PermissionDenied, ValidationFailed
from apps.core.money import Money
from apps.emrooz import calendar
from apps.emrooz import services as cal
from apps.ledger import recurring
from apps.ledger import services as ledger
from apps.safar.models import Trip
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db

AZAR_1405 = (1405, 9)  # 1 Azar 1405 = 2026-11-22, a Sunday (the grid starts on Saturday)


@pytest.fixture
def home(user):
    circle = circles.create_circle(owner=user, name="خانه")
    ali = Membership.objects.get(circle=circle, user=user)
    sara = Membership.objects.create(circle=circle, user=UserFactory())
    viewer = Membership.objects.create(
        circle=circle, user=UserFactory(), role=Membership.Role.VIEWER
    )
    return ali, sara, viewer


def test_month_bounds_follow_the_jalali_calendar() -> None:
    assert calendar.month_bounds(*AZAR_1405) == (dt.date(2026, 11, 22), dt.date(2026, 12, 21))
    assert calendar.month_bounds(1405, 12)[1] == dt.date(2027, 3, 20)  # Esfand 29 (non-leap)
    assert calendar.month_bounds(1403, 12)[1] == dt.date(2025, 3, 20)  # Esfand 30 (leap)


def test_month_view_lists_every_day_and_what_is_on_it(home) -> None:
    ali, sara, _ = home
    day = dt.date(2026, 11, 25)
    ledger.add_expense(
        sara, description="شام", amount=Money(300_000), spent_on=day,
        split_input={"members": [str(ali.pk), str(sara.pk)]},
    )  # fmt: skip
    cal.add_note(ali, on=day, title="تولد مریم", note="کیک بخریم")
    Trip.objects.create(
        circle=ali.circle, title="شمال", start_date=day, end_date=day, created_by=ali
    )
    recurring.create(
        ali, description="اجاره", amount=Money(5_000_000), first_due=dt.date(2026, 12, 1),
        unit="month", split_input={"members": [str(ali.pk)]},
    )  # fmt: skip

    from apps.emrooz import selectors

    month = selectors.month_view(ali, *AZAR_1405)
    assert (month["month_name"], len(month["days"])) == ("آذر", 30)
    assert month["leading_blanks"] == 1  # 1 Azar is a Sunday, one cell after Saturday
    by_day = {d["date"]: d for d in month["days"]}
    busy = by_day[day]
    assert busy["expenses"] == {"count": 1, "total": 300_000}
    assert [n["title"] for n in busy["notes"]] == ["تولد مریم"] and busy["notes"][0]["mine"]
    assert [t["title"] for t in busy["trips"]] == ["شمال"]
    assert by_day[dt.date(2026, 12, 1)]["recurring"][0]["description"] == "اجاره"
    assert by_day[dt.date(2026, 11, 26)]["expenses"] is None  # an empty day stays empty
    assert (
        by_day[dt.date(2026, 11, 27)]["is_friday"] and by_day[dt.date(2026, 11, 27)]["is_holiday"]
    )


def test_voided_expenses_do_not_count(home) -> None:
    from apps.emrooz import selectors

    ali, _, _ = home
    day = dt.date(2026, 11, 25)
    e = ledger.add_expense(
        ali, description="اشتباه", amount=Money(10_000), spent_on=day,
        split_input={"members": [str(ali.pk)]},
    )  # fmt: skip
    ledger.void_expense(ali, e)
    assert selectors.month_view(ali, *AZAR_1405)["days"][3]["expenses"] is None


def test_notes_follow_the_permission_matrix(home) -> None:
    ali, sara, viewer = home
    day = dt.date(2026, 11, 25)
    with pytest.raises(PermissionDenied):
        cal.add_note(viewer, on=day, title="نه")
    note = cal.add_note(sara, on=day, title="قرار")
    third = Membership.objects.create(circle=ali.circle, user=UserFactory())
    with pytest.raises(PermissionDenied):
        cal.remove_note(third, note.pk)  # a member cannot remove someone else's note
    cal.remove_note(ali, note.pk)  # the owner can


def test_note_validation(home) -> None:
    ali, _, _ = home
    for bad in ("   ", ""):
        with pytest.raises(ValidationFailed):
            cal.add_note(ali, on=dt.date(2026, 11, 25), title=bad)
    with pytest.raises(ValidationFailed):
        cal.add_note(ali, on=dt.date(2099, 1, 1), title="خیلی دور")
    for i in range(cal.MAX_NOTES_PER_DAY):
        cal.add_note(ali, on=dt.date(2026, 11, 25), title=f"n{i}")
    with pytest.raises(ValidationFailed):
        cal.add_note(ali, on=dt.date(2026, 11, 25), title="بیش از حد")


def test_month_costs_a_fixed_number_of_queries(home, api) -> None:
    """Never one query per day: a month with plenty on it costs what an empty month costs."""
    ali, sara, _ = home
    url = reverse("calendar", args=[ali.circle_id])
    with CaptureQueriesContext(connection) as empty:
        assert api.get(url, {"year": 1405, "month": 9}).status_code == 200
    for d in range(22, 30):
        day = dt.date(2026, 11, d)
        cal.add_note(ali, on=day, title="x")
        ledger.add_expense(
            sara, description="e", amount=Money(1000), spent_on=day,
            split_input={"members": [str(ali.pk)]},
        )  # fmt: skip
    with CaptureQueriesContext(connection) as busy:
        assert api.get(url, {"year": 1405, "month": 9}).status_code == 200
    assert len(busy) == len(empty) <= 10


def test_calendar_api(api, home) -> None:
    ali, _, _ = home
    url = reverse("calendar", args=[ali.circle_id])
    r = api.post(
        reverse("calendar-notes", args=[ali.circle_id]),
        {"on": "2026-11-25", "title": "جلسه"}, format="json",
    )  # fmt: skip
    assert r.status_code == 201 and r.json()["mine"]
    body = api.get(url, {"year": 1405, "month": 9}).json()
    assert body["days"][3]["notes"][0]["title"] == "جلسه"
    assert api.get(url, {"year": 1405, "month": 13}).status_code in (400, 422)  # bad month
    assert api.get(url).status_code == 200  # defaults to the current month
    assert (
        api.delete(reverse("calendar-note", args=[ali.circle_id, r.json()["id"]])).status_code
        == 204
    )
    stranger = APIClient()
    stranger.force_authenticate(UserFactory())
    assert stranger.get(url).status_code == 404
