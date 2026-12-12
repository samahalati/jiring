"""Read-side queries. No side effects; returns querysets ready for serialisation."""

from __future__ import annotations

import uuid

from django.db.models import QuerySet

from apps.accounts.models import User
from apps.core.exceptions import NotFound

from .models import Circle, Invite, Membership


def circles_for_user(user: User) -> QuerySet[Circle]:
    return Circle.objects.filter(memberships__user=user).distinct().order_by("-created_at")


def members_of(circle: Circle) -> QuerySet[Membership]:
    return circle.memberships.select_related("user").order_by("created_at")


def membership_of(user: User, circle_id: uuid.UUID) -> Membership:
    """The caller's membership in the circle, or NotFound (hides existence from outsiders)."""
    try:
        return Membership.objects.select_related("circle").get(user=user, circle_id=circle_id)
    except Membership.DoesNotExist as exc:
        raise NotFound("حلقه پیدا نشد", code="circle_not_found") from exc


def get_member(circle: Circle, member_id: uuid.UUID) -> Membership:
    try:
        return circle.memberships.select_related("user").get(pk=member_id)
    except Membership.DoesNotExist as exc:
        raise NotFound("عضو پیدا نشد", code="member_not_found") from exc


def usable_invite(token: str) -> Invite:
    try:
        invite = Invite.objects.select_related("circle").get(token=token)
    except Invite.DoesNotExist as exc:
        raise NotFound("لینک دعوت معتبر نیست", code="invite_not_found") from exc
    if not invite.is_usable:
        raise NotFound("لینک دعوت منقضی شده است", code="invite_expired")
    return invite
