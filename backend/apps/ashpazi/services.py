from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from typing import Any

from django.db import IntegrityError, transaction

from apps.circles.models import Membership
from apps.circles.permissions import Perm, require
from apps.core.events import publish
from apps.core.exceptions import Conflict, ValidationFailed
from apps.core.money import Money
from apps.ledger import services as ledger
from apps.ledger.models import Category

from . import selectors
from .events import GroceriesBought
from .models import Ingredient, MealPlanEntry, Price, Purchase, Recipe, RecipeLine

MAX_RANGE_DAYS = 31


# --- prices -----------------------------------------------------------------------------------
def record_prices(feed: Mapping[str, int], *, source: str) -> int:
    """Append a price row for each known ingredient whose price changed; return how many."""
    current = {i.name: i.price for i in selectors.ingredients()}  # type: ignore[attr-defined]
    fresh = [
        Price(ingredient=ing, rials=int(rials), source=source)
        for ing in Ingredient.objects.filter(name__in=feed)
        if (rials := feed[ing.name]) > 0 and current.get(ing.name) != rials
    ]
    Price.objects.bulk_create(fresh)
    return len(fresh)


# --- recipes ----------------------------------------------------------------------------------
def _clean_lines(lines: list[dict[str, Any]]) -> list[tuple[Ingredient, int]]:
    if not lines:
        raise ValidationFailed("حداقل یک ماده‌ی اولیه لازم است", code="no_lines")
    ids = [ln["ingredient"] for ln in lines]
    if len(set(ids)) != len(ids):
        raise ValidationFailed("یک ماده را فقط یک بار بنویس", code="duplicate_ingredient")
    found = Ingredient.objects.in_bulk(ids)
    if len(found) != len(ids):
        raise ValidationFailed("ماده‌ی نامعتبر", code="unknown_ingredient")
    return [(found[ln["ingredient"]], ln["qty"]) for ln in lines]


@transaction.atomic
def save_recipe(
    actor: Membership, *, lines: list[dict[str, Any]], instance: Recipe | None = None, **data: Any
) -> Recipe:
    require(actor, Perm.EDIT_MEALS)
    if instance is not None and instance.circle_id != actor.circle_id:
        raise Conflict("دستورهای عمومی قابل ویرایش نیستند", code="recipe_readonly")
    pairs = _clean_lines(lines)
    if instance is None:
        instance = Recipe.objects.create(circle=actor.circle, created_by=actor, **data)
    else:
        for k, v in data.items():
            setattr(instance, k, v)
        instance.save()
        instance.lines.all().delete()
    RecipeLine.objects.bulk_create(
        RecipeLine(recipe=instance, ingredient=i, qty=q) for i, q in pairs
    )
    return instance


def delete_recipe(actor: Membership, recipe: Recipe) -> None:
    require(actor, Perm.EDIT_MEALS)
    if recipe.circle_id != actor.circle_id:
        raise Conflict("دستورهای عمومی قابل حذف نیستند", code="recipe_readonly")
    recipe.delete()


# --- meal plan --------------------------------------------------------------------------------
def plan_meal(
    actor: Membership, *, day: date, meal: str, recipe: Recipe, servings: int
) -> MealPlanEntry:
    """Upsert the slot (one meal per day+meal), so re-planning replaces rather than duplicates."""
    require(actor, Perm.EDIT_MEALS)
    entry, _ = MealPlanEntry.objects.update_or_create(
        circle=actor.circle, day=day, meal=meal, defaults={"recipe": recipe, "servings": servings}
    )
    return entry


def unplan_meal(actor: Membership, entry: MealPlanEntry) -> None:
    require(actor, Perm.EDIT_MEALS)
    entry.delete()


# --- groceries -> ledger ----------------------------------------------------------------------
def check_range(start: date, end: date) -> None:
    if end < start or (end - start).days >= MAX_RANGE_DAYS:
        raise ValidationFailed("بازه‌ی تاریخ نامعتبر است", code="bad_range")


@transaction.atomic
def buy_groceries(
    actor: Membership, *, start: date, end: date, amount: int | None = None
) -> Purchase:
    """Book the shopping list as one shared ledger expense (default: the estimated total).
    The unique (circle, start, end) key is the arbiter if two people tap "bought" together."""
    require(actor, Perm.EDIT_MEALS)
    check_range(start, end)
    listing = selectors.shopping_list(actor.circle, start, end)
    final = listing["total"] if amount is None else amount
    if not listing["rows"]:
        raise ValidationFailed("برنامه‌ی غذایی این بازه خالی است", code="empty_list")
    if final <= 0:
        raise ValidationFailed("مبلغ باید بیشتر از صفر باشد", code="invalid_amount")
    try:
        with transaction.atomic():
            purchase = Purchase.objects.create(
                circle=actor.circle, start=start, end=end, amount=final, created_by=actor
            )
    except IntegrityError as exc:
        raise Conflict("خرید این بازه قبلاً ثبت شده", code="already_bought") from exc
    ids = [str(m) for m in actor.circle.memberships.values_list("pk", flat=True)]
    purchase.expense = ledger.add_expense(
        actor,
        description="خرید مواد غذایی",
        amount=Money(final),
        split_input={"members": ids},
        category=Category.FOOD,
        spent_on=end,
        tag=purchase.tag,
    )
    purchase.save(update_fields=["expense"])
    publish(
        GroceriesBought(
            circle_id=str(actor.circle_id),
            amount=final,
            actor_id=str(actor.pk),
            participant_ids=ids,
        )
    )
    return purchase
