import datetime as dt

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.events import dispatch_pending
from apps.core.exceptions import PermissionDenied, ValidationFailed
from apps.core.models import OutboxMessage
from apps.core.money import Money
from apps.ledger import budgets, selectors, services
from apps.ledger.models import Budget, BudgetAlert
from apps.notifications.models import Notification
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
EVENT = "ledger.budget_threshold_reached"
DAY = dt.date(2026, 3, 25)  # 5 Farvardin 1405


@pytest.fixture
def team(user):
    circle = circles.create_circle(owner=user, name="خانه")
    owner = Membership.objects.get(circle=circle, user=user)
    make = lambda role: Membership.objects.create(circle=circle, user=UserFactory(), role=role)  # noqa: E731
    return {
        "owner": owner,
        "admin": make("admin"),
        "member": make("member"),
        "viewer": make("viewer"),
    }


def spend(team, rials, *, category="food", day=DAY, who="member"):
    ids = [str(m.pk) for m in team["owner"].circle.memberships.all()]
    return services.add_expense(
        team[who], description="x", amount=Money(rials), category=category, spent_on=day,
        split_input={"members": ids},
    )  # fmt: skip


def events() -> list[dict]:
    return [
        m.payload for m in OutboxMessage.objects.filter(event_type=EVENT).order_by("created_at")
    ]


# --- pure ---------------------------------------------------------------------------------------
def test_jalali_month_bounds_including_the_leap_esfand() -> None:
    assert budgets.jalali_month(DAY) == (dt.date(2026, 3, 21), dt.date(2026, 4, 20), "1405-01")
    assert budgets.jalali_month(dt.date(2025, 3, 1)) == (
        dt.date(2025, 2, 19), dt.date(2025, 3, 20), "1403-12",
    )  # fmt: skip
    assert budgets.jalali_month(dt.date(2026, 9, 23))[2] == "1405-07"  # 1 Mehr


def test_thresholds() -> None:
    assert budgets.levels_reached(79, 100) == []
    assert budgets.levels_reached(80, 100) == [80]
    assert budgets.levels_reached(250, 100) == [80, 100]
    assert [budgets.state(s, 100) for s in (0, 79, 80, 99, 100, 300)] == [
        "ok", "ok", "warn", "warn", "over", "over",
    ]  # fmt: skip
    assert budgets.percent(5, 0) == 0


# --- rules --------------------------------------------------------------------------------------
def test_only_admins_set_budgets_and_input_is_validated(team) -> None:
    services.set_budget(team["admin"], category="food", limit=Money(1_000_000))
    for who in ("member", "viewer"):
        with pytest.raises(PermissionDenied):
            services.set_budget(team[who], category="food", limit=Money(1))
        with pytest.raises(PermissionDenied):
            services.remove_budget(team[who], category="food")
    with pytest.raises(ValidationFailed):
        services.set_budget(team["owner"], category="nope", limit=Money(5))
    with pytest.raises(ValidationFailed):
        services.set_budget(team["owner"], category="food", limit=Money(0))
    services.set_budget(team["owner"], category="food", limit=Money(2_000_000))  # upsert
    assert Budget.objects.get().limit == 2_000_000
    services.remove_budget(team["owner"], category="food")
    assert not Budget.objects.exists()


def test_each_threshold_alerts_once_per_month(team) -> None:
    services.set_budget(team["admin"], category="food", limit=Money(1_000_000))
    spend(team, 700_000)
    assert events() == []
    spend(team, 150_000)  # 85 %
    spend(team, 50_000)  # 90 %: still the same level
    assert [e["level"] for e in events()] == [80]
    spend(team, 200_000)  # 110 %
    spend(team, 500_000)  # more of the same: silence
    got = events()
    assert [e["level"] for e in got] == [80, 100]
    assert got[1]["spent"] == 1_100_000 and got[1]["period"] == "1405-01"
    assert BudgetAlert.objects.count() == 2


def test_a_big_expense_raises_one_event_for_the_highest_level_but_records_both(team) -> None:
    services.set_budget(team["admin"], category="food", limit=Money(1_000_000))
    spend(team, 1_200_000)
    assert [e["level"] for e in events()] == [100]
    assert sorted(BudgetAlert.objects.values_list("level", flat=True)) == [80, 100]


def test_scoped_to_category_month_and_live_expenses(team) -> None:
    services.set_budget(team["admin"], category="food", limit=Money(1_000_000))
    spend(team, 900_000, category="transport")  # other category
    spend(team, 500_000, day=dt.date(2026, 4, 25))  # 5 Ordibehesht: another month, own tally
    assert events() == []
    gone = spend(team, 400_000)
    services.void_expense(team["member"], gone)
    spend(team, 300_000)  # the voided 400k does not count
    assert events() == []
    spend(team, 600_000, day=dt.date(2026, 4, 26))  # now Ordibehesht reaches its own limit
    assert [e["period"] for e in events()] == ["1405-02"]


def test_without_a_budget_nothing_happens(team) -> None:
    spend(team, 9_000_000)
    assert events() == [] and not BudgetAlert.objects.exists()


def test_status_rows(team) -> None:
    services.set_budget(team["admin"], category="food", limit=Money(1_000_000))
    services.set_budget(team["admin"], category="fun", limit=Money(500_000))
    spend(team, 850_000)
    spend(team, 100_000, day=dt.date(2026, 5, 1))  # outside the month asked about
    status = selectors.budget_status(team["owner"].circle, DAY)
    assert (status["period"], status["start"], status["end"]) == (
        "1405-01", dt.date(2026, 3, 21), dt.date(2026, 4, 20),
    )  # fmt: skip
    rows = {r["category"]: r for r in status["rows"]}
    assert (rows["food"]["spent"], rows["food"]["percent"], rows["food"]["state"]) == (
        850_000,
        85,
        "warn",
    )
    assert (rows["fun"]["spent"], rows["fun"]["state"]) == (0, "ok")


def test_everyone_registered_is_notified_once(team) -> None:
    services.set_budget(team["admin"], category="food", limit=Money(1_000_000))
    spend(team, 1_000_000)
    dispatch_pending()
    dispatch_pending()  # re-delivery is harmless
    got = Notification.objects.filter(kind="budget_alert")
    assert got.count() == 4  # owner, admin, member, viewer (all registered)
    first = got.first()
    assert "خوراک" in first.title and "تمام شد" in first.title


def test_budget_query_count_is_constant(team, django_assert_max_num_queries) -> None:
    for cat in ("food", "fun", "bills", "stay"):
        services.set_budget(team["admin"], category=cat, limit=Money(1_000_000))
        spend(team, 100_000, category=cat)
    with django_assert_max_num_queries(3):
        selectors.budget_status(team["owner"].circle, DAY)


def test_api_roundtrip_and_rbac(team) -> None:
    cid = team["owner"].circle_id
    url = reverse("budgets", args=[cid])

    def client(who):
        c = APIClient()
        c.force_authenticate(team[who].user)
        return c

    res = client("admin").put(url, {"category": "food", "limit": 1_000_000}, format="json")
    assert res.status_code == 200 and res.json()["rows"][0]["limit"] == 1_000_000
    assert client("viewer").get(url).json()["rows"][0]["category"] == "food"  # anyone reads
    assert (
        client("member").put(url, {"category": "food", "limit": 5}, format="json").status_code
        == 403
    )
    assert (
        client("admin").put(url, {"category": "food", "limit": 0}, format="json").status_code == 400
    )
    assert client("member").delete(reverse("budget-detail", args=[cid, "food"])).status_code == 403
    assert client("owner").delete(reverse("budget-detail", args=[cid, "food"])).status_code == 204
    assert client("viewer").get(url).json()["rows"] == []
    stranger = APIClient()
    stranger.force_authenticate(UserFactory())
    assert stranger.get(url).status_code in (403, 404)
