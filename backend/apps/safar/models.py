from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.db.models import F, Q

from apps.circles.models import Circle, Membership
from apps.core.models import TimeStampedModel, UUIDModel
from apps.ledger.models import Expense


class Trip(UUIDModel, TimeStampedModel):
    """A trip planned by a circle. Its money lives in the ledger, linked by `tag`."""

    class Kind(models.TextChoices):
        SHOMAL = "shomal", "North (sea & forest)"
        KAVIR = "kavir", "Desert"
        KUH = "kuh", "Mountain"
        SHAHR = "shahr", "City"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        PLANNING = "planning", "Planning"
        BOOKED = "booked", "Booked"
        DONE = "done", "Done"
        CANCELLED = "cancelled", "Cancelled"

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="trips")
    title = models.CharField(max_length=80)
    destination = models.CharField(max_length=80, blank=True)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.OTHER)
    start_date = models.DateField()
    end_date = models.DateField()
    budget = models.BigIntegerField(null=True, blank=True, help_text="Rials")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNING)
    created_by = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering: ClassVar = ["start_date", "created_at"]
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")), name="trip_dates_ok"
            ),
            models.CheckConstraint(
                condition=Q(budget__isnull=True) | Q(budget__gte=0), name="trip_budget_ok"
            ),
        ]

    @property
    def tag(self) -> str:
        return f"trip:{self.pk}"

    def __str__(self) -> str:
        return self.title


class ItineraryItem(UUIDModel):
    class Kind(models.TextChoices):
        SIGHT = "sight", "Sight"
        FOOD = "food", "Food"
        STAY = "stay", "Stay"
        MOVE = "move", "Transport"
        FUN = "fun", "Activity"

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="itinerary")
    day = models.DateField()
    time = models.TimeField(null=True, blank=True)
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.SIGHT)
    title = models.CharField(max_length=100)
    place = models.CharField(max_length=120, blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    est_cost = models.BigIntegerField(default=0, help_text="Rials, whole group")
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering: ClassVar = ["day", "time", "title"]
        indexes: ClassVar = [models.Index(fields=["trip", "day"])]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(est_cost__gte=0), name="item_cost_ok"),
            models.CheckConstraint(
                condition=Q(lat__isnull=True, lng__isnull=True)
                | Q(lat__gte=-90, lat__lte=90, lng__gte=-180, lng__lte=180),
                name="item_coords_ok",
            ),
        ]


class PackingItem(UUIDModel):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="packing")
    title = models.CharField(max_length=80)
    qty = models.PositiveSmallIntegerField(default=1)
    assignee = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    done = models.BooleanField(default=False)

    class Meta:
        ordering: ClassVar = ["done", "title"]


class Reservation(UUIDModel, TimeStampedModel):
    class Kind(models.TextChoices):
        HOTEL = "hotel", "Hotel / villa"
        FLIGHT = "flight", "Flight"
        TRAIN = "train", "Train"
        BUS = "bus", "Bus"
        CAR = "car", "Car rental"
        OTHER = "other", "Other"

    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="reservations")
    kind = models.CharField(max_length=8, choices=Kind.choices, default=Kind.HOTEL)
    title = models.CharField(max_length=100)
    code = models.CharField(max_length=40, blank=True, help_text="Booking / ticket number")
    amount = models.BigIntegerField(default=0, help_text="Rials, whole group")
    date = models.DateField(null=True, blank=True)
    url = models.URLField(blank=True)
    expense = models.OneToOneField(
        Expense, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering: ClassVar = ["date", "created_at"]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(amount__gte=0), name="reservation_amount_ok")
        ]


class Poll(UUIDModel, TimeStampedModel):
    trip = models.ForeignKey(Trip, on_delete=models.CASCADE, related_name="polls")
    question = models.CharField(max_length=140)
    multiple = models.BooleanField(default=False)
    closed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")

    class Meta:
        ordering: ClassVar = ["-created_at"]


class PollOption(UUIDModel):
    poll = models.ForeignKey(Poll, on_delete=models.CASCADE, related_name="options")
    label = models.CharField(max_length=80)

    class Meta:
        ordering: ClassVar = ["id"]


class Vote(UUIDModel):
    option = models.ForeignKey(PollOption, on_delete=models.CASCADE, related_name="votes")
    member = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["option", "member"], name="one_vote_per_option")
        ]
