"""Read side of Ashpazi. Prices are loaded once per request, then costing is pure Python."""

from __future__ import annotations

import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from typing import Any

from django.db.models import OuterRef, Q, QuerySet, Subquery
from django.utils import timezone

from apps.circles.models import Circle, Membership
from apps.core.exceptions import NotFound

from .costing import Costed, Line, cost_recipe, line_cost, scale_qty
from .matching import Match, match_recipe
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


def ingredients(q: str = "") -> QuerySet[Ingredient]:
    """Catalogue annotated with today's price and the price ~30 days ago (for the trend arrow)."""
    newest = Price.objects.filter(ingredient=OuterRef("pk")).order_by("-recorded_at")
    month_ago = timezone.now() - timedelta(days=30)
    qs = Ingredient.objects.annotate(
        price=Subquery(newest.values("rials")[:1]),
        price_30d=Subquery(newest.filter(recorded_at__lte=month_ago).values("rials")[:1]),
    )
    return qs.filter(name__icontains=q.strip()) if q.strip() else qs


def _prices() -> dict[uuid.UUID, int | None]:
    return {i.pk: i.price for i in ingredients()}  # type: ignore[attr-defined]


def _bulk_lines(recipes: Iterable[Recipe]) -> dict[uuid.UUID, list[Line]]:
    """The costed lines of many recipes from ONE flat query plus the (already needed) ingredient
    catalogue. Hydrating `lines__ingredient` model instances for a few hundred recipes cost ~3x more
    than the matching itself; plain tuples are all the maths needs."""
    ids = [r.pk for r in recipes]
    catalogue = {i.pk: i for i in ingredients()}
    out: dict[uuid.UUID, list[Line]] = {pk: [] for pk in ids}
    rows = RecipeLine.objects.filter(recipe_id__in=ids).values_list(
        "recipe_id", "ingredient_id", "qty"
    )
    for recipe_id, ingredient_id, qty in rows:
        ing = catalogue[ingredient_id]
        price = ing.price  # type: ignore[attr-defined]
        out[recipe_id].append(
            Line(str(ingredient_id), ing.name, ing.unit, qty, ing.pack_qty, price)
        )
    return out


def _lines(recipe: Recipe, prices: dict[uuid.UUID, int | None]) -> list[Line]:
    return [
        Line(
            str(ln.ingredient_id),
            ln.ingredient.name,
            ln.ingredient.unit,
            ln.qty,
            ln.ingredient.pack_qty,
            prices.get(ln.ingredient_id),
        )
        for ln in recipe.lines.all()
    ]


def visible_recipes(circle: Circle) -> QuerySet[Recipe]:
    return Recipe.objects.filter(Q(circle=circle) | Q(circle__isnull=True))


def costed(
    recipe: Recipe, servings: int | None = None, prices: dict[uuid.UUID, int | None] | None = None
) -> Costed:
    prices = _prices() if prices is None else prices
    return cost_recipe(
        _lines(recipe, prices), recipe.base_servings, servings or recipe.base_servings
    )


def recipes(
    circle: Circle, *, q: str = "", max_per_serving: int | None = None
) -> list[tuple[Recipe, Costed]]:
    """Cheapest first. `max_per_serving` answers "what can we cook tonight for under X?"."""
    qs = visible_recipes(circle)
    if q.strip():
        qs = qs.filter(title__icontains=q.strip())
    found = list(qs)
    lines = _bulk_lines(found)
    rows = [(r, cost_recipe(lines[r.pk], r.base_servings, r.base_servings)) for r in found]
    if max_per_serving is not None:
        rows = [(r, c) for r, c in rows if c.per_serving <= max_per_serving]
    return sorted(rows, key=lambda rc: (rc[1].per_serving, rc[0].title))


def get_recipe(circle: Circle, recipe_id: uuid.UUID) -> Recipe:
    try:
        return visible_recipes(circle).prefetch_related("lines__ingredient").get(pk=recipe_id)
    except Recipe.DoesNotExist as exc:
        raise NotFound("دستور پخت پیدا نشد", code="recipe_not_found") from exc


def get_import(circle: Circle, import_id: uuid.UUID) -> RecipeImport:
    try:
        return RecipeImport.objects.get(pk=import_id, circle=circle)
    except RecipeImport.DoesNotExist as exc:
        raise NotFound("درخواست پیدا نشد", code="import_not_found") from exc


def pantry(circle: Circle, scope: str, me: Membership) -> QuerySet[PantryItem]:
    """ "mine": everything I own. "circle": what the whole circle has shared (mine included)."""
    items = PantryItem.objects.filter(circle=circle).select_related("ingredient")
    return items.filter(owner=me) if scope == "mine" else items.filter(shared=True)


def _stock(items: Iterable[PantryItem]) -> tuple[dict[str, int], dict[str, int]]:
    """(quantity on hand, days until the earliest expiry) per ingredient, summed over owners."""
    today = timezone.localdate()
    have: dict[str, int] = defaultdict(int)
    days_left: dict[str, int] = {}
    for it in items:
        key = str(it.ingredient_id)
        have[key] += it.qty
        if it.expires_on is not None:
            days_left[key] = min(days_left.get(key, 10**6), (it.expires_on - today).days)
    return dict(have), days_left


def what_can_i_make(
    circle: Circle,
    me: Membership,
    *,
    scope: str,
    servings: int | None = None,
    max_missing: int | None = None,
) -> list[tuple[Recipe, Match, int]]:
    """Every visible recipe matched against the pantry, best first. Items that already expired
    do not count as stock. Returns (recipe, match, servings)."""
    today = timezone.localdate()
    have, days_left = _stock(
        i for i in pantry(circle, scope, me) if i.expires_on is None or i.expires_on >= today
    )
    found = list(visible_recipes(circle))
    lines = _bulk_lines(found)
    rows = []
    for recipe in found:
        n = servings or recipe.base_servings
        match = match_recipe(lines[recipe.pk], recipe.base_servings, n, have, days_left)
        if max_missing is None or len(match.missing) <= max_missing:
            rows.append((recipe, match, n))
    return sorted(rows, key=lambda r: (*r[1].rank, r[0].title))


def plan(circle: Circle, start: date, end: date) -> list[tuple[MealPlanEntry, Costed]]:
    entries = (
        MealPlanEntry.objects.filter(circle=circle, day__range=(start, end))
        .select_related("recipe")
        .prefetch_related("recipe__lines__ingredient")
    )
    prices = _prices()
    return [(e, costed(e.recipe, e.servings, prices)) for e in entries]


def shopping_list(circle: Circle, start: date, end: date) -> dict[str, Any]:
    """Everything the planned meals need, summed per ingredient *before* costing so rounding
    happens once per item, as it would at the shop."""
    purchase = Purchase.objects.filter(circle=circle, start=start, end=end).first()
    if purchase:  # bought: show the list as it was, not what is left to buy now it is stocked
        return _listing(start, end, purchase.lines, [], purchase)
    prices = _prices()
    today = timezone.localdate()
    have, _ = _stock(
        i
        for i in PantryItem.objects.filter(circle=circle, shared=True)
        if i.expires_on is None or i.expires_on >= today
    )
    need: dict[str, list[Any]] = defaultdict(list)  # id -> [name, unit, qty, pack, price]
    for entry, _ in plan(circle, start, end):
        for ln in _lines(entry.recipe, prices):
            row = need.setdefault(ln.ingredient_id, [ln.name, ln.unit, 0, ln.pack_qty, ln.price])
            row[2] += scale_qty(ln.qty, entry.recipe.base_servings, entry.servings)
    rows, covered = [], []
    for i, (n, u, qty, pack, p) in sorted(need.items(), key=lambda kv: kv[1][0]):
        buy = max(qty - have.get(i, 0), 0)  # the circle's shared pantry covers what it can
        if buy:
            rows.append(
                {
                    "ingredient": i,
                    "name": n,
                    "unit": u,
                    "need": qty,
                    "have": min(have.get(i, 0), qty),
                    "qty": buy,
                    "price": p,
                    "cost": line_cost(buy, p, pack),
                }
            )
        else:
            covered.append(n)
    return _listing(start, end, rows, covered, None)


def _listing(
    start: date,
    end: date,
    rows: list[dict[str, Any]],
    covered: list[str],
    purchase: Purchase | None,
) -> dict[str, Any]:
    return {
        "start": start,
        "end": end,
        "rows": rows,
        "covered": covered,
        "total": sum(r["cost"] for r in rows),
        "missing": [r["name"] for r in rows if r["price"] is None],
        "purchase": purchase,
    }
