from __future__ import annotations

from collections.abc import Mapping
from datetime import date, timedelta
from typing import Any

import httpx
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.circles.models import Membership
from apps.circles.permissions import Perm, require
from apps.core.events import publish
from apps.core.exceptions import (
    Conflict,
    DomainError,
    NotFound,
    PermissionDenied,
    RateLimited,
    ValidationFailed,
)
from apps.core.money import Money
from apps.ledger import services as ledger
from apps.ledger.models import Category

from . import crawl, selectors
from .costing import scale_qty
from .events import GroceriesBought
from .ingredient_text import CatalogueItem, parse_lines
from .models import (
    Ingredient,
    MealPlanEntry,
    PantryItem,
    Price,
    Purchase,
    Recipe,
    RecipeImport,
    RecipeLine,
)

MAX_RANGE_DAYS = 31
IMPORTS_PER_HOUR = 20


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


# --- pantry -----------------------------------------------------------------------------------
def set_pantry_item(
    actor: Membership,
    *,
    ingredient: Ingredient,
    qty: int,
    expires_on: date | None = None,
    shared: bool = True,
) -> PantryItem:
    """Upsert *my* row for this ingredient (unique (owner, ingredient) keeps it idempotent)."""
    require(actor, Perm.EDIT_MEALS)
    if qty <= 0:
        raise ValidationFailed("مقدار باید بیشتر از صفر باشد", code="invalid_qty")
    item, _ = PantryItem.objects.update_or_create(
        owner=actor, ingredient=ingredient,
        defaults={"circle": actor.circle, "qty": qty, "expires_on": expires_on, "shared": shared},
    )  # fmt: skip
    return item


def remove_pantry_item(actor: Membership, item: PantryItem) -> None:
    require(actor, Perm.EDIT_MEALS)
    if item.owner_id != actor.pk:
        raise PermissionDenied("فقط صاحب این قلم می‌تواند آن را حذف کند", code="forbidden:not_owner")
    item.delete()


# --- meal plan --------------------------------------------------------------------------------
def plan_meal(
    actor: Membership, *, day: date, meal: str, recipe: Recipe, servings: int
) -> MealPlanEntry:
    """Upsert the slot (one meal per day+meal), so re-planning replaces rather than duplicates.
    Re-planning the very same cooked meal keeps it cooked (no second pantry deduction); a
    different recipe or headcount is a new meal."""
    require(actor, Perm.EDIT_MEALS)
    slot: dict[str, Any] = {"circle": actor.circle, "day": day, "meal": meal}
    current = MealPlanEntry.objects.filter(**slot).first()
    if (
        current
        and current.cooked_at
        and (current.recipe_id, current.servings) == (recipe.pk, servings)
    ):
        return current
    entry, _ = MealPlanEntry.objects.update_or_create(
        **slot, defaults={"recipe": recipe, "servings": servings, "cooked_at": None}
    )
    return entry


def unplan_meal(actor: Membership, entry: MealPlanEntry) -> None:
    require(actor, Perm.EDIT_MEALS)
    entry.delete()


@transaction.atomic
def mark_cooked(actor: Membership, entry: MealPlanEntry) -> dict[str, list[dict[str, Any]]]:
    """ "We cooked it": take the recipe's (scaled) quantities out of the pantry, soonest-to-expire
    first, from the circle's shared items plus my own. Cooking is a fact, so a short pantry does
    not block it: what could not be covered is reported back. The row lock on the entry makes a
    double tap deduct once; the second gets 409."""
    require(actor, Perm.EDIT_MEALS)
    try:  # re-read under the lock, scoped to my circle (it may have been unplanned meanwhile)
        entry = (
            MealPlanEntry.objects.select_for_update()
            .select_related("recipe")
            .get(pk=entry.pk, circle=actor.circle)
        )
    except MealPlanEntry.DoesNotExist as exc:
        raise NotFound("برنامه پیدا نشد", code="entry_not_found") from exc
    if entry.cooked_at:
        raise Conflict("این وعده قبلاً پخته‌شده ثبت شده", code="already_cooked")
    today = timezone.localdate()
    used: list[dict[str, Any]] = []
    short: list[dict[str, Any]] = []
    for line in entry.recipe.lines.select_related("ingredient"):
        need = scale_qty(line.qty, entry.recipe.base_servings, entry.servings)
        stock = (
            PantryItem.objects.select_for_update()
            .filter(circle=actor.circle, ingredient=line.ingredient)
            .filter(Q(shared=True) | Q(owner=actor))
            .filter(Q(expires_on__isnull=True) | Q(expires_on__gte=today))
            .order_by(F("expires_on").asc(nulls_last=True), "created_at")
        )
        left = need
        for item in stock:
            take = min(item.qty, left)
            left -= take
            if take == item.qty:
                item.delete()
            else:
                item.qty -= take
                item.save(update_fields=["qty", "updated_at"])
            if not left:
                break
        row = {"ingredient": line.ingredient.name, "unit": line.ingredient.unit}
        if need - left:
            used.append({**row, "qty": need - left})
        if left:
            short.append({**row, "qty": left})
    entry.cooked_at = timezone.now()
    entry.save(update_fields=["cooked_at"])
    return {"used": used, "short": short}


def _stock_up(actor: Membership, rows: list[dict[str, Any]]) -> None:
    """Bought goods go into my pantry (shared by default), added to what I already hold."""
    for row in rows:
        item, created = PantryItem.objects.select_for_update().get_or_create(
            owner=actor,
            ingredient_id=row["ingredient"],
            defaults={"circle": actor.circle, "qty": row["qty"]},
        )
        if not created:
            item.qty += row["qty"]
            item.save(update_fields=["qty", "updated_at"])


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
    if Purchase.objects.filter(circle=actor.circle, start=start, end=end).exists():
        raise Conflict("خرید این بازه قبلاً ثبت شده", code="already_bought")
    listing = selectors.shopping_list(actor.circle, start, end)
    final = listing["total"] if amount is None else amount
    if not listing["rows"]:
        if listing["covered"]:
            raise ValidationFailed(
                "همه‌ی مواد لازم در خانه هست؛ چیزی برای خرید نیست", code="nothing_to_buy"
            )
        raise ValidationFailed("برنامه‌ی غذایی این بازه خالی است", code="empty_list")
    if final <= 0:
        raise ValidationFailed("مبلغ باید بیشتر از صفر باشد", code="invalid_amount")
    try:
        with transaction.atomic():
            purchase = Purchase.objects.create(
                circle=actor.circle,
                start=start,
                end=end,
                amount=final,
                lines=listing["rows"],
                created_by=actor,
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
    _stock_up(actor, listing["rows"])
    publish(
        GroceriesBought(
            circle_id=str(actor.circle_id),
            amount=final,
            actor_id=str(actor.pk),
            participant_ids=ids,
        )
    )
    return purchase


# --- recipe import from the web ---------------------------------------------------------------
def request_import(actor: Membership, *, query: str = "", url: str = "") -> RecipeImport:
    """Queue a web lookup: by name (finds links) or by link (reads the recipe)."""
    require(actor, Perm.EDIT_MEALS)
    query, url = query.strip(), url.strip()
    if bool(query) == bool(url):
        raise ValidationFailed("اسم غذا یا لینک دستور را بنویس", code="query_or_url")
    if not crawl.enabled() or (query and not crawl.can_search()):
        raise Conflict("خواندن دستور از وب برای این سرویس فعال نیست", code="import_disabled")
    if url:
        crawl.check_url(url)
    recent = RecipeImport.objects.filter(
        requested_by=actor, created_at__gt=timezone.now() - timedelta(hours=1)
    )
    if recent.count() >= IMPORTS_PER_HOUR:
        raise RateLimited("تعداد درخواست‌ها بیش از حد مجاز است", code="import_limit")
    job = RecipeImport.objects.create(
        circle=actor.circle, requested_by=actor, query=query[:100], url=url
    )
    from .tasks import run_import  # tasks imports this module

    transaction.on_commit(lambda: run_import.delay(str(job.pk)))
    return job


def _draft(raw: crawl.RawRecipe, url: str) -> dict[str, Any]:
    catalogue = [CatalogueItem(str(i.pk), i.name, i.unit) for i in Ingredient.objects.all()]
    parsed = parse_lines(raw.ingredients, catalogue)
    matched = [p for p in parsed if p.ingredient and p.qty]
    return {
        "title": raw.title[:80],
        "base_servings": min(max(raw.servings or 4, 1), 50),
        "minutes": min(max(raw.minutes or 30, 1), 1440),
        "steps": raw.steps[:4000],
        "source_url": url,
        "lines": [
            {
                "ingredient": p.ingredient.id,
                "name": p.ingredient.name,
                "unit": p.ingredient.unit,
                "qty": p.qty,
                "approx": p.approx,
                "text": p.text,
            }
            for p in matched
            if p.ingredient
        ][:40],
        "unmatched": [
            {"text": p.text[:200], "reason": p.reason} for p in parsed if p not in matched
        ][:40],
    }


def run_import(job_id: str) -> None:
    """Do the lookup (network) and store the outcome; never raises, the row carries the result."""
    job = RecipeImport.objects.filter(pk=job_id, status=RecipeImport.Status.PENDING).first()
    if job is None:
        return
    try:
        if job.url:
            job.draft = _draft(crawl.read_recipe(job.url), job.url)
        else:
            job.candidates = [{"title": c.title, "url": c.url} for c in crawl.search(job.query)]
            if not job.candidates:
                raise crawl.CrawlError("چیزی پیدا نشد؛ اسم دیگری امتحان کن", code="no_results")
        job.status = RecipeImport.Status.READY
    except DomainError as exc:
        job.status, job.error = RecipeImport.Status.FAILED, exc.message[:200]
    except httpx.HTTPError:
        job.status, job.error = (
            RecipeImport.Status.FAILED,
            "سایت جواب نداد؛ کمی بعد دوباره امتحان کن",
        )
    job.save(update_fields=["status", "candidates", "draft", "error", "updated_at"])
