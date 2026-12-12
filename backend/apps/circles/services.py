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
from .permissions import Perm, require

INVITE_TTL = timedelta(days=7)


@transaction.atomic
def create_circle(*, owner: User, name: str) -> Circle:
    circle = Circle.objects.create(name=clean_name(name, field="نام حلقه"), created_by=owner)
    Membership.objects.create(circle=circle, user=owner, role=Membership.Role.OWNER)
    publish(CircleCreated(circle_id=str(circle.id), owner_id=str(owner.id)))
    return circle


@transaction.atomic
def add_guest(*, actor: Membership, name: str) -> Membership:
    """Add someone by name only, so expenses can be recorded before they sign up."""
    require(actor, Perm.ADD_GUEST)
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
    require(actor, Perm.INVITE)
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


@transaction.atomic
def change_role(*, actor: Membership, target: Membership, role: str) -> Membership:
    """Owners assign roles. A circle always keeps at least one owner."""
    require(actor, Perm.MANAGE_ROLES, "فقط مدیر اصلی می‌تواند نقش‌ها را تغییر دهد")
    if role not in Membership.Role.values:
        raise ValidationFailed("نقش نامعتبر است", code="invalid_role")
    if target.circle_id != actor.circle_id:
        raise ValidationFailed("عضو در این حلقه نیست", code="unknown_member")
    if target.is_guest and role == Membership.Role.OWNER:
        raise ValidationFailed("مهمان نمی‌تواند مدیر اصلی شود", code="invalid_role")
    if target.role == Membership.Role.OWNER and role != Membership.Role.OWNER:
        owners = Membership.objects.select_for_update().filter(
            circle_id=actor.circle_id, role=Membership.Role.OWNER
        )
        if owners.count() <= 1:
            raise Conflict("حلقه باید حداقل یک مدیر اصلی داشته باشد", code="last_owner")
    target.role = role
    target.save(update_fields=["role", "updated_at"])
    return target
