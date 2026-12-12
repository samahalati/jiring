"""Pure recipe costing: no Django, no I/O, exact integer Rials.

Rounding is explicit and one-directional so the numbers a person sees always add up:
quantities scale *up* (never buy too little), a line's cost rounds half-up once.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Line:
    ingredient_id: str
    name: str
    unit: str
    qty: int  # base units for the recipe's `base_servings`
    pack_qty: int
    price: int | None  # Rials per pack_qty, None = not priced yet


@dataclass(frozen=True, slots=True)
class CostedLine:
    ingredient_id: str
    name: str
    unit: str
    qty: int
    price: int | None
    cost: int


@dataclass(frozen=True, slots=True)
class Costed:
    servings: int
    lines: list[CostedLine]
    total: int
    per_serving: int
    missing: list[str]  # ingredients without a price, so the total is a lower bound


def scale_qty(qty: int, base_servings: int, servings: int) -> int:
    """qty * servings / base_servings, rounded up."""
    return -(-qty * servings // base_servings)


def line_cost(qty: int, price: int | None, pack_qty: int) -> int:
    return 0 if price is None else (qty * price + pack_qty // 2) // pack_qty


def cost_recipe(lines: Iterable[Line], base_servings: int, servings: int) -> Costed:
    costed = []
    for ln in lines:
        qty = scale_qty(ln.qty, base_servings, servings)
        costed.append(
            CostedLine(
                ln.ingredient_id,
                ln.name,
                ln.unit,
                qty,
                ln.price,
                line_cost(qty, ln.price, ln.pack_qty),
            )
        )
    total = sum(c.cost for c in costed)
    per = -(-total // servings) if servings else 0
    return Costed(servings, costed, total, per, [c.name for c in costed if c.price is None])
