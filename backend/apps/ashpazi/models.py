from __future__ import annotations

from typing import ClassVar

from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.circles.models import Circle, Membership
from apps.core.models import TimeStampedModel, UUIDModel
from apps.ledger.models import Expense


class Ingredient(UUIDModel):
    """Global catalogue. Quantities are whole numbers of the base unit (g, ml or pieces); a price
    quotes `pack_qty` base units (1000 g = a kilo, 1000 ml = a litre, 1 piece)."""

    class Unit(models.TextChoices):
        GRAM = "g", "Gram"
        ML = "ml", "Millilitre"
        PIECE = "piece", "Piece"

    name = models.CharField(max_length=60, unique=True)
    unit = models.CharField(max_length=5, choices=Unit.choices, default=Unit.GRAM)
    pack_qty = models.PositiveIntegerField(default=1000)

    class Meta:
        ordering: ClassVar = ["name"]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(pack_qty__gt=0), name="ingredient_pack_ok")
        ]

    def __str__(self) -> str:
        return self.name


class Price(UUIDModel):
    """Append-only price history: today's price is the newest row, trends come for free."""

    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE, related_name="prices")
    rials = models.BigIntegerField(help_text="Rials per Ingredient.pack_qty base units")
    recorded_at = models.DateTimeField(default=timezone.now)
    source = models.CharField(max_length=20, default="manual")

    class Meta:
        ordering: ClassVar = ["-recorded_at"]
        indexes: ClassVar = [models.Index(fields=["ingredient", "-recorded_at"])]
        constraints: ClassVar = [models.CheckConstraint(condition=Q(rials__gt=0), name="price_ok")]


class Recipe(UUIDModel, TimeStampedModel):
    """`circle=None` means part of the shared catalogue (read-only for circles)."""

    circle = models.ForeignKey(
        Circle, null=True, blank=True, on_delete=models.CASCADE, related_name="recipes"
    )
    title = models.CharField(max_length=80)
    base_servings = models.PositiveSmallIntegerField(default=4)
    minutes = models.PositiveSmallIntegerField(default=30)
    steps = models.TextField(blank=True)
    created_by = models.ForeignKey(
        Membership, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    class Meta:
        ordering: ClassVar = ["title"]
        constraints: ClassVar = [
            models.CheckConstraint(condition=Q(base_servings__gte=1), name="recipe_servings_ok")
        ]


class RecipeLine(UUIDModel):
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="lines")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="+")
    qty = models.PositiveIntegerField()

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["recipe", "ingredient"], name="one_line_per_ingredient"
            ),
            models.CheckConstraint(condition=Q(qty__gt=0), name="line_qty_ok"),
        ]


class MealPlanEntry(UUIDModel):
    class Meal(models.TextChoices):
        LUNCH = "lunch", "Lunch"
        DINNER = "dinner", "Dinner"

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="meal_plan")
    day = models.DateField()
    meal = models.CharField(max_length=6, choices=Meal.choices, default=Meal.DINNER)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE, related_name="+")
    servings = models.PositiveSmallIntegerField(default=4)
    cooked_at = models.DateTimeField(
        null=True, blank=True, help_text="Set once the pantry has been deducted for this meal"
    )

    class Meta:
        ordering: ClassVar = ["day", "meal"]
        constraints: ClassVar = [
            models.UniqueConstraint(fields=["circle", "day", "meal"], name="one_meal_per_slot"),
            models.CheckConstraint(condition=Q(servings__gte=1), name="entry_servings_ok"),
        ]


class PantryItem(UUIDModel, TimeStampedModel):
    """What one member has at home. `shared` items count towards the circle's combined pantry;
    unshared ones only help their owner's own matches."""

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="pantry")
    owner = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="pantry")
    ingredient = models.ForeignKey(Ingredient, on_delete=models.PROTECT, related_name="+")
    qty = models.PositiveIntegerField(help_text="Base units (g / ml / pieces)")
    expires_on = models.DateField(null=True, blank=True)
    shared = models.BooleanField(default=True)

    class Meta:
        ordering: ClassVar = ["ingredient__name"]
        indexes: ClassVar = [models.Index(fields=["circle", "shared"])]
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["owner", "ingredient"], name="one_pantry_row_per_owner_ingredient"
            ),
            models.CheckConstraint(condition=Q(qty__gt=0), name="pantry_qty_ok"),
        ]


class Purchase(UUIDModel, TimeStampedModel):
    """One grocery run for a date range; the unique key makes a double click buy exactly once."""

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="purchases")
    start = models.DateField()
    end = models.DateField()
    amount = models.BigIntegerField()
    lines = models.JSONField(default=list, help_text="The shopping list as it was bought")
    expense = models.OneToOneField(
        Expense, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_by = models.ForeignKey(Membership, on_delete=models.PROTECT, related_name="+")

    class Meta:
        constraints: ClassVar = [
            models.UniqueConstraint(
                fields=["circle", "start", "end"], name="one_purchase_per_range"
            ),
            models.CheckConstraint(condition=Q(end__gte=F("start")), name="purchase_range_ok"),
        ]

    @property
    def tag(self) -> str:
        return f"meals:{self.pk}"


class RecipeImport(UUIDModel, TimeStampedModel):
    """One web lookup. A `query` finds recipe links (`candidates`); a `url` reads one recipe into a
    `draft` the user reviews before saving it as a normal recipe. Runs in Celery, so the page can
    show progress instead of waiting on someone else's website."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="recipe_imports")
    requested_by = models.ForeignKey(Membership, on_delete=models.CASCADE, related_name="+")
    query = models.CharField(max_length=100, blank=True)
    url = models.URLField(max_length=500, blank=True)
    status = models.CharField(max_length=7, choices=Status.choices, default=Status.PENDING)
    candidates = models.JSONField(default=list)
    draft = models.JSONField(null=True, blank=True)
    error = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering: ClassVar = ["-created_at"]
        indexes: ClassVar = [models.Index(fields=["requested_by", "-created_at"])]
        constraints: ClassVar = [
            models.CheckConstraint(
                condition=(Q(query="") & ~Q(url="")) | (~Q(query="") & Q(url="")),
                name="import_query_xor_url",
            )
        ]
