"""Circle use-cases. Every write goes through here and is atomic."""

from __future__ import annotations

import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.core.events import publish
from apps.core.exceptions import Conflict, PermissionDenied, ValidationFailed
from apps.core.validation import clean_name

from . import selectors
from .events import CircleCreated, MemberJoined
from .models import Circle, Invite, Membership

INVITE_TTL = timedelta(days=7)


@transaction.atomic
def create_circle(*, owner: User, name: str) -> Circle:
    circle = Circle.objects.create(name=clean_name(name, field="نام حلقه"), created_by=owner)
    Membership.objects.create(circle=circle, user=owner, role=Membership.Role.OWNER)
    publish(CircleCreated(circle_id=str(circle.id), owner_id=str(owner.id)))
    return circle


def _require_owner(actor: Membership) -> None:
    if actor.role != Membership.Role.OWNER:
        raise PermissionDenied("فقط مدیر حلقه می‌تواند این کار را انجام دهد")


@transaction.atomic
def add_guest(*, actor: Membership, name: str) -> Membership:
    """Add someone by name only, so expenses can be recorded before they sign up."""
    name = clean_name(name, field="نام مهمان")
    try:
        with transaction.atomic():  # savepoint: a lost race must not poison the outer transaction
            return Membership.objects.create(circle=actor.circle, guest_name=name)
    except (
        IntegrityError
    ) as exc:  # uniq_guest_name_per_circle: the DB is the arbiter, not a pre-check
        raise Conflict("این نام قبلاً اضافه شده است", code="duplicate_guest") from exc


@transaction.atomic
def create_invite(*, actor: Membership) -> Invite:
    _require_owner(actor)
    if actor.user is None:  # guests cannot own a circle; defensive for the type checker
        raise PermissionDenied("مهمان نمی‌تواند دعوت بسازد")
    return Invite.objects.create(
        circle=actor.circle, created_by=actor.user, expires_at=timezone.now() + INVITE_TTL
    )


@transaction.atomic
def join_with_invite(
    *, user: User, token: str, claim_membership_id: uuid.UUID | None = None
) -> Membership:
    """Join via an invite link. Passing `claim_membership_id` takes over a guest entry so the
    person inherits every expense that was already recorded under that name."""
    invite = selectors.usable_invite(token)
    circle = invite.circle
    existing = Membership.objects.filter(circle=circle, user=user).first()
    if existing:
        return existing

    claimed = False
    if claim_membership_id:
        guest = (
            Membership.objects.select_for_update()
            .filter(circle=circle, pk=claim_membership_id, user__isnull=True)
            .first()
        )
        if guest is None:
            raise ValidationFailed("این مهمان قابل ادعا نیست", code="invalid_claim")
        guest.user, guest.guest_name, claimed = user, "", True
        guest.save(update_fields=["user", "guest_name", "updated_at"])
        membership = guest
    else:
        membership = Membership.objects.create(circle=circle, user=user)
    publish(
        MemberJoined(
            circle_id=str(circle.id), membership_id=str(membership.id), claimed_guest=claimed
        )
    )
    return membership
