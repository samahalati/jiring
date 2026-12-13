from __future__ import annotations

from typing import ClassVar

from django.db import models

from apps.circles.models import Circle, Membership
from apps.core.models import TimeStampedModel, UUIDModel


class CalendarNote(UUIDModel, TimeStampedModel):
    """A thing a member put on a day of the circle's calendar (a plan, a reminder, a deadline).
    Visible to the whole circle; its author (or an admin) may remove it."""

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="calendar_notes")
    on = models.DateField()
    title = models.CharField(max_length=80)
    note = models.TextField(blank=True, max_length=500)
    created_by = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="+")

    class Meta:
        ordering: ClassVar = ["on", "created_at"]
        indexes: ClassVar = [models.Index(fields=["circle", "on"], name="note_circle_day_idx")]
