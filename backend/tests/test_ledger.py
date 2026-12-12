import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.exceptions import PermissionDenied, ValidationFailed
from apps.core.models import OutboxMessage
from apps.core.money import Money
from apps.ledger import selectors, services
from apps.ledger.models import Expense, Settlement
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def trio(user):
    """A circle with an owner (ali), a registered member (sara) and a guest (reza)."""
    circle = circles.create_circle(owner=user, name="سفر شمال")
    ali = Membership.objects.get(circle=circle, user=user)
    sara = Membership.objects.create(circle=circle, user=UserFactory())
    reza = circles.add_guest(actor=ali, name="رضا")
    return ali, sara, reza


def ids(*ms):
    return [str(m.pk) for m in ms]


def test_equal_split_updates_balances(trio) -> None:
    ali, sara, reza = trio
    services.add_expense(ali, description="ویلا", amount=Money(3_000_000),
                         split_kind="equal", split_input={"members": ids(ali, sara, reza)})  # fmt: skip
    net = selectors.balances(ali.circle)
    assert net[ali.pk] == Money(2_000_000)
    assert net[sara.pk] == net[reza.pk] == Money(-1_000_000)
    assert sum(b.rials for b in net.values()) == 0


def test_multi_payer_and_settlement_flow(trio) -> None:
    ali, sara, reza = trio
    services.add_expense(ali, description="شام", amount=Money(900),
                         paid_by={ali.pk: Money(600), sara.pk: Money(300)},
                         split_kind="equal", split_input={"members": ids(ali, sara, reza)})  # fmt: skip
    plan = services.suggested_plan(ali)
    assert [(p["sender"], p["receiver"], p["amount"]) for p in plan] == [(reza.pk, ali.pk, 300)]

    pending = services.record_settlement(
        reza_actor := ali, sender_id=reza.pk, receiver_id=ali.pk, amount=Money(300)
    )
    assert pending.status == "confirmed"  # the receiver recorded it, so no second step
    assert reza_actor and selectors.balances(ali.circle)[reza.pk] == Money(0)


def test_pending_settlement_needs_receiver_confirmation(trio) -> None:
    ali, sara, _ = trio
    services.add_expense(ali, description="x", amount=Money(1000),
                         split_kind="equal", split_input={"members": ids(ali, sara)})  # fmt: skip
    s = services.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(500))
    assert s.status == "pending" and selectors.balances(ali.circle)[sara.pk] == Money(-500)
    with pytest.raises(PermissionDenied):
        services.confirm_settlement(sara, s)
    services.confirm_settlement(ali, s)
    assert selectors.balances(ali.circle)[sara.pk] == Money(0)
    assert services.confirm_settlement(ali, s).status == "confirmed"  # idempotent


def test_rejected_settlement_never_counts(trio) -> None:
    ali, sara, _ = trio
    s = services.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(10))
    services.reject_settlement(ali, s)
    assert selectors.balances(ali.circle)[sara.pk] == Money(0)


def test_edit_voids_and_replaces_keeping_history(trio) -> None:
    ali, sara, _ = trio
    old = services.add_expense(ali, description="غذا", amount=Money(1000),
                               split_kind="equal", split_input={"members": ids(ali, sara)})  # fmt: skip
    new = services.edit_expense(ali, old, amount=Money(2000))
    old.refresh_from_db()
    assert old.voided_at and new.replaces_id == old.pk
    assert Expense.objects.filter(circle=ali.circle).count() == 2
    assert selectors.balances(ali.circle)[ali.pk] == Money(1000)  # only the replacement counts


def test_void_permissions_and_idempotence(trio) -> None:
    ali, sara, _ = trio
    e = services.add_expense(sara, description="x", amount=Money(100),
                             split_kind="equal", split_input={"members": ids(ali, sara)})  # fmt: skip
    other = Membership.objects.create(circle=ali.circle, user=UserFactory())
    with pytest.raises(PermissionDenied):
        services.void_expense(other, e)
    services.void_expense(ali, e)  # owner may
    services.void_expense(sara, e)  # repeat is a no-op
    assert OutboxMessage.objects.filter(event_type="ledger.expense_voided").count() == 1


@pytest.mark.parametrize(
    "kwargs",
    [
        {"amount": Money(0)},
        {"paid_by": {"x": Money(1)}},  # replaced below with a real id
        {"split_kind": "equal", "split_input": {"members": []}},
    ],
)
def test_invalid_expenses_are_rejected_atomically(trio, kwargs) -> None:
    ali, sara, _ = trio
    base = {"description": "x", "amount": Money(1000), "split_kind": "equal",
            "split_input": {"members": ids(ali, sara)}}  # fmt: skip
    if "paid_by" in kwargs:
        kwargs = {"paid_by": {ali.pk: Money(1)}}  # does not add up to the total
    with pytest.raises(ValidationFailed):
        services.add_expense(ali, **{**base, **kwargs})
    assert (
        not Expense.objects.exists()
        and not OutboxMessage.objects.filter(event_type="ledger.expense_added").exists()
    )


def test_outsider_member_cannot_be_in_a_split(trio) -> None:
    ali, *_ = trio
    stranger = Membership.objects.create(
        circle=circles.create_circle(owner=UserFactory(), name="y"), user=UserFactory()
    )
    with pytest.raises(ValidationFailed):
        services.add_expense(ali, description="x", amount=Money(10),
                             split_kind="equal", split_input={"members": ids(ali, stranger)})  # fmt: skip


# --- HTTP ------------------------------------------------------------------------------------
def test_expense_api_roundtrip_with_idempotency_key(api: APIClient, user, trio) -> None:
    ali, sara, reza = trio
    url = reverse("expense-list", args=[ali.circle_id])
    body = {"description": "بنزین", "amount": 1_200_000, "category": "transport",
            "split_kind": "shares", "split": {"shares": {str(ali.pk): 2, str(sara.pk): 1}}}  # fmt: skip
    first = api.post(url, body, format="json", headers={"Idempotency-Key": "k1"})
    retry = api.post(url, body, format="json", headers={"Idempotency-Key": "k1"})
    assert first.status_code == retry.status_code == 201 and first.data["id"] == retry.data["id"]
    assert Expense.objects.count() == 1
    assert [s["amount"] for s in first.data["shares"]] == [800_000, 400_000]

    listing = api.get(url, {"category": "transport", "q": "بنز"})
    assert len(listing.data["results"]) == 1 and listing.data["next"] is None
    assert api.get(url, {"category": "food"}).data["results"] == []


def test_balances_plan_summary_and_csv_endpoints(api: APIClient, trio) -> None:
    ali, sara, reza = trio
    services.add_expense(ali, description="کافه", amount=Money(600), category="food",
                         split_kind="equal", split_input={"members": ids(ali, sara, reza)})  # fmt: skip
    cid = ali.circle_id
    rows = api.get(reverse("balances", args=[cid])).data
    assert rows[0]["display_name"] and sum(r["balance"] for r in rows) == 0
    assert len(api.get(reverse("settle-up", args=[cid])).data) == 2
    summary = api.get(reverse("summary", args=[cid])).data
    assert summary["total"] == 600 and summary["by_category"][0]["category"] == "food"
    csv = api.get(reverse("expense-export", args=[cid]))
    assert (
        csv["Content-Type"].startswith("text/csv")
        and "کافه" in b"".join(csv.streaming_content).decode()
    )


def test_non_member_cannot_see_ledger(api: APIClient) -> None:
    other = circles.create_circle(owner=UserFactory(), name="secret")
    assert api.get(reverse("expense-list", args=[other.pk])).status_code == 404


def test_settlement_endpoints(api: APIClient, user, trio) -> None:
    ali, sara, _ = trio
    url = reverse("settlement-list", args=[ali.circle_id])
    res = api.post(
        url, {"sender": str(sara.pk), "receiver": str(ali.pk), "amount": 500}, format="json"
    )
    assert res.status_code == 201 and res.data["status"] == "confirmed"  # `api` is Ali = receiver
    assert Settlement.objects.count() == 1
