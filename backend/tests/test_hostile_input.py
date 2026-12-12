"""Out-of-range numbers, bad dates and wrong JSON shapes must be 4xx, never a DB error (500).

transaction=True so one failed statement cannot poison the following requests."""

import datetime as dt

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.ashpazi import services as ash
from apps.ashpazi.models import Ingredient, Price
from apps.circles import services as circles
from apps.circles.models import Membership
from apps.safar import services as safar

pytestmark = pytest.mark.django_db(transaction=True)
BIG = 10**30


def test_hostile_input_never_causes_a_500(user):
    circle = circles.create_circle(owner=user, name="c")
    me = Membership.objects.get(circle=circle, user=user)
    c = APIClient(raise_request_exception=False)
    c.force_authenticate(user)
    cid = circle.pk
    egg = Ingredient.objects.create(name="egg", unit="piece", pack_qty=1)
    Price.objects.create(ingredient=egg, rials=10)
    trip = safar.create_trip(
        me,
        title="t",
        kind="shomal",
        start_date=dt.date(2026, 3, 21),
        end_date=dt.date(2026, 3, 25),
        budget=None,
    )
    rec = ash.save_recipe(
        me,
        title="r",
        base_servings=1,
        minutes=1,
        steps="",
        lines=[{"ingredient": egg.pk, "qty": 1}],
    )
    ash.plan_meal(me, day=dt.date(2026, 3, 21), meal="dinner", recipe=rec, servings=1)
    cases = [
        (
            "post",
            reverse("expense-list", args=[cid]),
            {
                "description": "x",
                "amount": 9 * 10**18,
                "split_kind": "equal",
                "split_input": {"members": [str(me.pk)]},
            },
        ),
        (
            "post",
            reverse("expense-list", args=[cid]),
            {
                "description": "x",
                "amount": 10**20,
                "split_kind": "equal",
                "split_input": {"members": [str(me.pk)]},
            },
        ),
        (
            "post",
            reverse("expense-list", args=[cid]),
            {
                "description": "x",
                "amount": BIG,
                "split_kind": "equal",
                "split_input": {"members": [str(me.pk)]},
            },
        ),
        (
            "post",
            reverse("expense-list", args=[cid]),
            {"description": "x", "amount": 5, "split_kind": "equal", "split_input": "bad"},
        ),
        (
            "post",
            reverse("trip-list", args=[cid]),
            {"title": "t", "start_date": "2026-03-21", "end_date": "2026-03-22", "budget": BIG},
        ),
        (
            "post",
            reverse("trip-list", args=[cid]),
            {"title": "t", "start_date": "0001-01-01", "end_date": "9999-12-31"},
        ),
        (
            "post",
            reverse("itinerary-list", args=[cid, trip.pk]),
            {"day": "2026-03-22", "title": "t", "est_cost": BIG},
        ),
        (
            "post",
            reverse("itinerary-list", args=[cid, trip.pk]),
            {"day": "2026-03-22", "title": "t", "lat": 1e30, "lng": 2},
        ),
        ("post", reverse("reservation-list", args=[cid, trip.pk]), {"title": "t", "amount": BIG}),
        ("post", reverse("packing-list", args=[cid, trip.pk]), {"title": "t", "qty": BIG}),
        (
            "put",
            reverse("meal-plan", args=[cid]),
            {"day": "2026-03-21", "meal": "dinner", "recipe": str(rec.pk), "servings": BIG},
        ),
        ("put", reverse("meal-plan", args=[cid]), {"day": "bad", "meal": "x", "recipe": "nope"}),
        (
            "post",
            reverse("shopping", args=[cid]),
            {"start": "2026-03-21", "end": "2026-03-21", "amount": BIG},
        ),
        (
            "post",
            reverse("recipe-list", args=[cid]),
            {"title": "x", "lines": [{"ingredient": str(egg.pk), "qty": BIG}]},
        ),
        (
            "post",
            reverse("recipe-list", args=[cid]),
            {"title": "x", "lines": [{"ingredient": "nope", "qty": 1}]},
        ),
        ("post", reverse("recipe-list", args=[cid]), {"title": "x", "lines": "nope"}),
        ("post", reverse("recipe-list", args=[cid]), [1, 2]),
        ("get", reverse("meal-plan", args=[cid]) + "?start=2026-03-21&end=2026-01-01", None),
        ("get", reverse("meal-plan", args=[cid]) + "?start=99999-01-01", None),
        ("get", reverse("recipe-list", args=[cid]) + "?max_per_serving=" + str(BIG), None),
        ("get", reverse("recipe-list", args=[cid]) + "?q=" + "x" * 5000, None),
        ("get", reverse("expense-list", args=[cid]) + "?tag=" + "x" * 500, None),
        ("get", reverse("expense-list", args=[cid]) + "?limit=999999999999999999999", None),
        ("get", reverse("expense-list", args=[cid]) + "?min_amount=" + str(BIG), None),
    ]
    bad = []
    for method, url, body in cases:
        r = (
            getattr(c, method)(url, body, format="json")
            if body is not None
            else getattr(c, method)(url)
        )
        if r.status_code >= 500:
            bad.append((method, url[:70], str(body)[:60], r.status_code))
    assert not bad, bad
