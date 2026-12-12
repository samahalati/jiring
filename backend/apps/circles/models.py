from __future__ import annotations

import secrets
from typing import ClassVar

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel, UUIDModel


class Circle(UUIDModel, TimeStampedModel):
    """A group of people who share money, trips, meals. The core of every Jiring module."""

    name = models.CharField(max_length=80)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+"
    )

    def __str__(self) -> str:
        return self.name


class Membership(UUIDModel, TimeStampedModel):
    """A person in a circle. `user` is NULL for a *guest*: someone added by name who has
    not signed up yet. Money records point at the membership, so a guest can later claim
    it and keep their history."""

    class Role(models.TextChoices):
        OWNER = "owner", "Owner"
        ADMIN = "admin", "Admin"
        MEMBER = "member", "Member"
        VIEWER = "viewer", "Viewer"  # read-only: sees everything, changes nothing

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="memberships",
    )
    guest_name = models.CharField(max_length=60, blank=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.MEMBER)

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["circle", "user"],
                condition=Q(user__isnull=False),
                name="uniq_user_per_circle",
            ),
            models.UniqueConstraint(
                fields=["circle", "guest_name"],
                condition=Q(user__isnull=True),
                name="uniq_guest_name_per_circle",
            ),
            models.CheckConstraint(
                condition=Q(user__isnull=False) | ~Q(guest_name=""), name="member_has_user_or_name"
            ),
        ]

    @property
    def is_guest(self) -> bool:
        return self.user_id is None

    @property
    def display_name(self) -> str:
        if self.user is not None:
            return self.user.display_name or self.user.phone
        return self.guest_name


def _new_token() -> str:
    return secrets.token_urlsafe(16)


class Invite(UUIDModel, TimeStampedModel):
    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="invites")
    token = models.CharField(max_length=32, unique=True, default=_new_token)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+"
    )
    expires_at = models.DateTimeField()
    revoked = models.BooleanField(default=False)

    def __str__(self) -> str:
        return f"invite:{self.circle_id}"

    @property
    def is_usable(self) -> bool:
        return not self.revoked and self.expires_at > timezone.now()
