import itertools

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.circles.permissions import ROLE_PERMS, Perm, can
from apps.core.exceptions import Conflict, PermissionDenied
from apps.core.money import Money
from apps.ledger import services as ledger
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
R = Membership.Role


@pytest.fixture
def team(user):
    circle = circles.create_circle(owner=user, name="rbac")
    owner = Membership.objects.get(circle=circle, user=user)
    make = lambda role: Membership.objects.create(circle=circle, user=UserFactory(), role=role)  # noqa: E731
    return {
        "owner": owner,
        "admin": make(R.ADMIN),
        "member": make(R.MEMBER),
        "viewer": make(R.VIEWER),
    }


def test_permission_matrix_is_monotonic() -> None:
    """Each role is a strict superset of the one below it (no accidental privilege gaps)."""
    chain = [R.VIEWER, R.MEMBER, R.ADMIN, R.OWNER]
    for lower, higher in itertools.pairwise(chain):
        assert ROLE_PERMS[lower] < ROLE_PERMS[higher]
    assert ROLE_PERMS[R.VIEWER] == frozenset()
    assert [p for p in Perm if p not in ROLE_PERMS[R.OWNER]] == []


@pytest.mark.parametrize(
    ("role", "perm", "allowed"),
    [
        ("viewer", Perm.ADD_EXPENSE, False),
        ("member", Perm.ADD_EXPENSE, True),
        ("member", Perm.INVITE, False),
        ("admin", Perm.INVITE, True),
        ("admin", Perm.MANAGE_ROLES, False),
        ("owner", Perm.MANAGE_ROLES, True),
    ],
)
def test_can(team, role: str, perm: Perm, allowed: bool) -> None:
    assert can(team[role], perm) is allowed


def test_viewer_is_strictly_read_only(team) -> None:
    viewer, owner = team["viewer"], team["owner"]
    with pytest.raises(PermissionDenied):
        ledger.add_expense(
            viewer, description="x", amount=Money(10), split_input={"members": [str(owner.pk)]}
        )
    with pytest.raises(PermissionDenied):
        circles.add_guest(actor=viewer, name="y")
    with pytest.raises(PermissionDenied):
        ledger.record_settlement(viewer, sender_id=viewer.pk, receiver_id=owner.pk, amount=Money(1))


def test_admin_can_void_others_but_member_cannot(team) -> None:
    owner, admin, member = team["owner"], team["admin"], team["member"]
    e = ledger.add_expense(
        owner, description="x", amount=Money(10), split_input={"members": [str(owner.pk)]}
    )
    with pytest.raises(PermissionDenied):
        ledger.void_expense(member, e)
    assert ledger.void_expense(admin, e).voided_at


def test_only_owner_changes_roles_and_last_owner_is_protected(team) -> None:
    owner, admin, member = team["owner"], team["admin"], team["member"]
    with pytest.raises(PermissionDenied):
        circles.change_role(actor=admin, target=member, role=R.ADMIN)
    assert circles.change_role(actor=owner, target=member, role=R.ADMIN).role == R.ADMIN
    with pytest.raises(Conflict):
        circles.change_role(actor=owner, target=owner, role=R.MEMBER)
    circles.change_role(actor=owner, target=admin, role=R.OWNER)  # a second owner...
    assert (
        circles.change_role(actor=owner, target=owner, role=R.ADMIN).role == R.ADMIN
    )  # ...now allowed


def test_role_endpoint_and_error_code(team) -> None:
    client = APIClient()
    client.force_authenticate(team["viewer"].user)
    url = reverse("expense-list", args=[team["owner"].circle_id])
    res = client.post(url, {"description": "x", "amount": 5}, format="json")
    assert res.status_code == 403 and res.data["error"]["code"] == "forbidden:add_expense"

    client.force_authenticate(team["owner"].user)
    res = client.patch(
        reverse("member-role", args=[team["owner"].circle_id, team["member"].pk]),
        {"role": "viewer"},
        format="json",
    )
    assert res.status_code == 200 and res.data["role"] == "viewer"
