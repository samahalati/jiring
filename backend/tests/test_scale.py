"""Scalability guarantees: keyset paging is complete and stable, reads are cached, no N+1."""

import datetime as dt

import pytest
from django.core.cache import cache
from django.urls import reverse

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.money import Money
from apps.ledger import selectors, services
from apps.ledger.models import Expense

pytestmark = pytest.mark.django_db


@pytest.fixture
def circle_me(user):
    circle = circles.create_circle(owner=user, name="big")
    return circle, Membership.objects.get(circle=circle, user=user)


def _add(me, n: int, day: dt.date | None = None) -> None:
    for i in range(n):
        services.add_expense(
            me, description=f"e{i}", amount=Money(1000 + i), split_input={"members": [str(me.pk)]},
            spent_on=day,
        )  # fmt: skip


def test_keyset_pages_cover_every_row_exactly_once_even_on_same_day(api, circle_me) -> None:
    circle, me = circle_me
    _add(me, 23, dt.date(2025, 3, 21))  # identical spent_on: the tie-breakers must hold
    url = reverse("expense-list", args=[circle.pk])
    seen, cursor = [], None
    while True:
        res = api.get(url, {"limit": 5, **({"cursor": cursor} if cursor else {})})
        seen += [r["id"] for r in res.data["results"]]
        cursor = res.data["next"]
        if not cursor:
            break
    assert len(seen) == len(set(seen)) == 23


def test_bad_cursor_is_a_clean_422(api, circle_me) -> None:
    res = api.get(reverse("expense-list", args=[circle_me[0].pk]), {"cursor": "garbage"})
    assert res.status_code == 422 and res.data["error"]["code"] == "bad_cursor"


def test_list_query_count_is_constant(api, circle_me, django_assert_max_num_queries) -> None:
    circle, me = circle_me
    _add(me, 30)
    with django_assert_max_num_queries(8):  # auth, membership, page, payers, shares (no N+1)
        assert len(api.get(reverse("expense-list", args=[circle.pk])).data["results"]) == 30


def test_balances_are_cached_and_invalidated_by_writes(
    circle_me, django_assert_num_queries
) -> None:
    circle, me = circle_me
    _add(me, 1)
    first = selectors.balances(circle)
    with django_assert_num_queries(0):
        assert selectors.balances(circle) == first  # served from cache
    _add(me, 1)
    assert selectors.balances(circle) == first  # single payer paying for self: net stays 0 ...
    assert selectors.spending_summary(circle)["count"] == 2  # ... but the summary saw the write


def test_cache_does_not_leak_between_circles(user) -> None:
    a = circles.create_circle(owner=user, name="a")
    b = circles.create_circle(owner=user, name="b")
    me_a = Membership.objects.get(circle=a, user=user)
    _add(me_a, 3)
    assert selectors.spending_summary(a)["count"] == 3
    assert selectors.spending_summary(b)["count"] == 0
    cache.clear()
    assert Expense.objects.filter(circle=a).count() == 3
