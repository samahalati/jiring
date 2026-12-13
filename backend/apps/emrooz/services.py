"""Writes of the circle calendar. Reads live in `selectors.py`."""

from __future__ import annotations

import uuid
from datetime import date

from django.utils import timezone

from apps.circles.models import Membership
from apps.circles.permissions import Perm, can, require
from apps.core.exceptions import NotFound, PermissionDenied, ValidationFailed

from .models import CalendarNote

MAX_NOTES_PER_DAY = 20  # a calendar cell must stay readable; also bounds abuse
HORIZON_DAYS = 366 * 3


def add_note(actor: Membership, *, on: date, title: str, note: str = "") -> CalendarNote:
    require(actor, Perm.EDIT_CALENDAR)
    title = title.strip()
    if not title:
        raise ValidationFailed("عنوان را بنویس", code="empty_title")
    if abs((on - timezone.localdate()).days) > HORIZON_DAYS:
        raise ValidationFailed("این تاریخ خیلی دور است", code="date_out_of_range")
    if CalendarNote.objects.filter(circle=actor.circle, on=on).count() >= MAX_NOTES_PER_DAY:
        raise ValidationFailed("برای این روز جای بیشتری نیست", code="day_full")
    return CalendarNote.objects.create(
        circle=actor.circle, on=on, title=title, note=note.strip(), created_by=actor
    )


def remove_note(actor: Membership, note_id: uuid.UUID) -> None:
    """The author may always remove their note; anyone else needs `MANAGE_CALENDAR`."""
    try:
        note = CalendarNote.objects.get(pk=note_id, circle=actor.circle)
    except CalendarNote.DoesNotExist as exc:
        raise NotFound("یادداشت پیدا نشد", code="note_not_found") from exc
    if note.created_by_id != actor.pk and not can(actor, Perm.MANAGE_CALENDAR):
        raise PermissionDenied("فقط نویسنده یا مدیر می‌تواند حذف کند", code="forbidden:note")
    note.delete()
