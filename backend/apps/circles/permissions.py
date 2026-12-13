"""RBAC for circles: roles -> permissions -> one `require()` guard used by every service.

Policy lives in ONE table (`ROLE_PERMS`). Services ask "may this member do X?", never
"is this member an owner?", so adding a role or moving a permission is a one-line change
and the matrix is unit-tested.
"""

from __future__ import annotations

from enum import StrEnum

from apps.core.exceptions import PermissionDenied

from .models import Membership

Role = Membership.Role


class Perm(StrEnum):
    ADD_EXPENSE = "add_expense"
    VOID_ANY_EXPENSE = "void_any_expense"  # others' expenses (your own you may always void)
    RECORD_SETTLEMENT = "record_settlement"
    MANAGE_SETTLEMENTS = "manage_settlements"  # confirm/record on behalf of others
    ADD_GUEST = "add_guest"
    INVITE = "invite"
    MANAGE_ROLES = "manage_roles"
    EDIT_TRIPS = "edit_trips"  # itinerary, packing, polls, reservations
    MANAGE_TRIPS = "manage_trips"  # create / delete a trip
    EDIT_MEALS = "edit_meals"  # recipes, meal plan, groceries
    MANAGE_BUDGETS = "manage_budgets"  # monthly category budgets
    EDIT_CALENDAR = "edit_calendar"  # add notes to the circle calendar (own notes are removable)
    MANAGE_CALENDAR = "manage_calendar"  # remove anyone's calendar note


_MEMBER = frozenset(
    {
        Perm.ADD_EXPENSE,
        Perm.RECORD_SETTLEMENT,
        Perm.ADD_GUEST,
        Perm.EDIT_TRIPS,
        Perm.EDIT_MEALS,
        Perm.EDIT_CALENDAR,
    }
)
_ADMIN = _MEMBER | {
    Perm.VOID_ANY_EXPENSE,
    Perm.MANAGE_SETTLEMENTS,
    Perm.INVITE,
    Perm.MANAGE_TRIPS,
    Perm.MANAGE_BUDGETS,
    Perm.MANAGE_CALENDAR,
}

ROLE_PERMS: dict[str, frozenset[Perm]] = {
    Role.OWNER: _ADMIN | {Perm.MANAGE_ROLES},
    Role.ADMIN: _ADMIN,
    Role.MEMBER: _MEMBER,
    Role.VIEWER: frozenset(),
}


def can(member: Membership, perm: Perm) -> bool:
    return perm in ROLE_PERMS.get(member.role, frozenset())


def require(member: Membership, perm: Perm, message: str = "") -> None:
    if not can(member, perm):
        raise PermissionDenied(
            message or "دسترسی کافی برای این کار ندارید", code=f"forbidden:{perm}"
        )
