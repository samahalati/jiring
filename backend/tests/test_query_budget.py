"""Query budgets: every read endpoint costs the same number of queries however much data the
circle has. A list view that quietly runs one query per row (N+1) fails here, not in production."""

import datetime as dt

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from apps.ashpazi.models import Ingredient, MealPlanEntry, PantryItem, Recipe, RecipeLine
from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.money import Money
from apps.ledger import recurring
from apps.ledger import services as ledger
from apps.notifications.models import Notification
from apps.safar.models import ItineraryItem, PackingItem, Poll, PollOption, Reservation, Trip
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
TODAY = dt.date.today()


@pytest.fixture
def home(user):
    circle = circles.create_circle(owner=user, name="خانه")
    return Membership.objects.get(circle=circle, user=user)


def grow(me: Membership, start: int, stop: int) -> None:
    """Add rows `start..stop` to every module the endpoints below read."""
    circle = me.circle
    for i in range(start, stop):
        member = Membership.objects.create(circle=circle, user=UserFactory())
        everyone = [str(m) for m in circle.memberships.values_list("pk", flat=True)]
        ledger.add_expense(
            member, description=f"e{i}", amount=Money(1000 + i), spent_on=TODAY,
            split_input={"members": everyone},
        )  # fmt: skip
        recurring.create(
            me, description=f"r{i}", amount=Money(5000), first_due=TODAY + dt.timedelta(days=i),
            unit="month", split_input={"members": everyone},
        )  # fmt: skip
        trip = Trip.objects.create(
            circle=circle, title=f"t{i}", start_date=TODAY, end_date=TODAY, created_by=me
        )
        ItineraryItem.objects.create(trip=trip, day=TODAY, title="x")
        PackingItem.objects.create(trip=trip, title="p", assignee=member)
        Reservation.objects.create(trip=trip, title="h", amount=10_000)
        poll = Poll.objects.create(trip=trip, question="q", created_by=me)
        PollOption.objects.create(poll=poll, label="a")
        ing = Ingredient.objects.create(name=f"ing{i}")
        recipe = Recipe.objects.create(circle=circle, title=f"rec{i}", created_by=me)
        RecipeLine.objects.create(recipe=recipe, ingredient=ing, qty=100)
        PantryItem.objects.create(circle=circle, owner=me, ingredient=ing, qty=500)
        MealPlanEntry.objects.create(
            circle=circle, day=TODAY + dt.timedelta(days=i // 2),
            meal="lunch" if i % 2 else "dinner", recipe=recipe,
        )  # fmt: skip
        Notification.objects.create(user=me.user, kind="k", title=f"n{i}", dedupe_key=f"d{i}")


def _urls(me: Membership) -> dict[str, str]:
    c, t = me.circle_id, Trip.objects.filter(circle=me.circle).first()
    out = {
        "members": reverse("member-list", args=[c]),
        "expenses": reverse("expense-list", args=[c]),
        "balances": reverse("balances", args=[c]),
        "settle-up": reverse("settle-up", args=[c]),
        "summary": reverse("summary", args=[c]),
        "recurring": reverse("recurring-list", args=[c]),
        "budgets": reverse("budgets", args=[c]),
        "trips": reverse("trip-list", args=[c]),
        "recipes": reverse("recipe-list", args=[c]),
        "pantry": reverse("pantry", args=[c]),
        "what-can-i-make": reverse("what-can-i-make", args=[c]),
        "meal-plan": reverse("meal-plan", args=[c]),
        "shopping": reverse("shopping", args=[c]),
        "today": reverse("today", args=[c]),
        "calendar": reverse("calendar", args=[c]),
        "notifications": reverse("notification-list"),
    }
    if t:
        for name in (
            "trip-detail",
            "itinerary-list",
            "packing-list",
            "reservation-list",
            "poll-list",
        ):
            out[name] = reverse(name, args=[c, t.pk])
    return out


def _cost(api, url: str) -> int:
    with CaptureQueriesContext(connection) as q:
        r = api.get(url)
    assert r.status_code == 200, (url, r.status_code, getattr(r, "data", None))
    return len(q)


def test_no_endpoint_grows_with_the_data(api, home) -> None:
    grow(home, 0, 2)
    small = {n: _cost(api, u) for n, u in _urls(home).items()}
    grow(home, 2, 14)
    big = {n: _cost(api, u) for n, u in _urls(home).items()}
    grew = {n: (small[n], big[n]) for n in small if big[n] > small[n]}
    assert not grew, f"N+1 suspected (queries at 2 rows vs 14 rows): {grew}"
