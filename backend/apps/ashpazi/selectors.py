"""Read side of Ashpazi. Prices are loaded once per request, then costing is pure Python."""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import date, timedelta
from typing import Any

from django.db.models import OuterRef, Q, QuerySet, Subquery
from django.utils import timezone

from apps.circles.models import Circle
from apps.core.exceptions import NotFound

from .costing import Costed, Line, cost_recipe, line_cost, scale_qty
from .models import Ingredient, MealPlanEntry, Price, Purchase, Recipe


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
    return Recipe.objects.filter(Q(circle=circle) | Q(circle__isnull=True)).prefetch_related(
        "lines__ingredient"
    )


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
    prices = _prices()
    rows = [(r, costed(r, None, prices)) for r in qs]
    if max_per_serving is not None:
        rows = [(r, c) for r, c in rows if c.per_serving <= max_per_serving]
    return sorted(rows, key=lambda rc: (rc[1].per_serving, rc[0].title))


def get_recipe(circle: Circle, recipe_id: uuid.UUID) -> Recipe:
    try:
        return visible_recipes(circle).get(pk=recipe_id)
    except Recipe.DoesNotExist as exc:
        raise NotFound("دستور پخت پیدا نشد", code="recipe_not_found") from exc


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
    prices = _prices()
    need: dict[str, list[Any]] = defaultdict(list)  # id -> [name, unit, qty, pack, price]
    for entry, _ in plan(circle, start, end):
        for ln in _lines(entry.recipe, prices):
            row = need.setdefault(ln.ingredient_id, [ln.name, ln.unit, 0, ln.pack_qty, ln.price])
            row[2] += scale_qty(ln.qty, entry.recipe.base_servings, entry.servings)
    rows = [
        {
            "ingredient": i,
            "name": n,
            "unit": u,
            "qty": qty,
            "price": p,
            "cost": line_cost(qty, p, pack),
        }
        for i, (n, u, qty, pack, p) in sorted(need.items(), key=lambda kv: kv[1][0])
    ]
    return {
        "start": start,
        "end": end,
        "rows": rows,
        "total": sum(r["cost"] for r in rows),
        "missing": [r["name"] for r in rows if r["price"] is None],
        "purchase": Purchase.objects.filter(circle=circle, start=start, end=end).first(),
    }
