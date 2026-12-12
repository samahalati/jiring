import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.circles import services
from apps.circles.models import Circle, Membership
from apps.core.exceptions import Conflict, NotFound, PermissionDenied
from apps.core.models import OutboxMessage
from tests.factories import CircleFactory, UserFactory

pytestmark = pytest.mark.django_db


def test_creating_a_circle_makes_the_creator_owner_and_emits_an_event(user: User) -> None:
    circle = services.create_circle(owner=user, name="  سفر شمال  ")
    assert circle.name == "سفر شمال"
    assert Membership.objects.get(circle=circle, user=user).role == "owner"
    assert OutboxMessage.objects.filter(event_type="circles.circle_created").count() == 1


def test_api_lists_only_my_circles(api: APIClient, user: User) -> None:
    mine = services.create_circle(owner=user, name="من")
    CircleFactory()  # someone else's
    res = api.get(reverse("circle-list"))
    assert [c["id"] for c in res.data] == [str(mine.id)]


def test_outsider_gets_404_not_403(api: APIClient) -> None:
    other = CircleFactory()
    assert api.get(reverse("circle-detail", args=[other.id])).status_code == 404


def test_guest_members_and_duplicate_names(user: User) -> None:
    circle = services.create_circle(owner=user, name="خانه")
    owner = Membership.objects.get(circle=circle, user=user)
    guest = services.add_guest(actor=owner, name="رضا")
    assert guest.is_guest
    assert guest.display_name == "رضا"
    with pytest.raises(Conflict):
        services.add_guest(actor=owner, name="رضا")


def test_only_owner_can_invite(user: User) -> None:
    circle = services.create_circle(owner=user, name="x")
    newcomer = UserFactory()
    invite = services.create_invite(actor=Membership.objects.get(circle=circle, user=user))
    member = services.join_with_invite(user=newcomer, token=invite.token)
    with pytest.raises(PermissionDenied):
        services.create_invite(actor=member)


def test_joining_is_idempotent(user: User) -> None:
    circle = services.create_circle(owner=user, name="x")
    invite = services.create_invite(actor=Membership.objects.get(circle=circle, user=user))
    newcomer = UserFactory()
    a = services.join_with_invite(user=newcomer, token=invite.token)
    b = services.join_with_invite(user=newcomer, token=invite.token)
    assert a.pk == b.pk
    assert circle.memberships.count() == 2


def test_guest_can_be_claimed_keeping_the_same_membership_id(user: User) -> None:
    circle = services.create_circle(owner=user, name="x")
    owner = Membership.objects.get(circle=circle, user=user)
    guest = services.add_guest(actor=owner, name="مریم")
    invite = services.create_invite(actor=owner)
    maryam = UserFactory()
    claimed = services.join_with_invite(
        user=maryam, token=invite.token, claim_membership_id=guest.id
    )
    assert claimed.pk == guest.pk
    assert claimed.user == maryam
    assert not claimed.is_guest


def test_revoked_or_unknown_invite_is_not_found(user: User) -> None:
    circle = services.create_circle(owner=user, name="x")
    invite = services.create_invite(actor=Membership.objects.get(circle=circle, user=user))
    invite.revoked = True
    invite.save()
    with pytest.raises(NotFound):
        services.join_with_invite(user=UserFactory(), token=invite.token)
    with pytest.raises(NotFound):
        services.join_with_invite(user=UserFactory(), token="nope")


def test_invite_flow_over_http(api: APIClient, user: User) -> None:
    circle = Circle.objects.get(pk=api.post(reverse("circle-list"), {"name": "تیم"}).data["id"])
    token = api.post(reverse("invite-create", args=[circle.id])).data["token"]
    joiner = APIClient()
    joiner.force_authenticate(UserFactory())
    assert joiner.post(reverse("invite-join", args=[token]), {}).status_code == 200
    assert len(joiner.get(reverse("member-list", args=[circle.id])).data) == 2
