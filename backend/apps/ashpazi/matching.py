"""Pure "what can I cook with what I have" logic. No Django, no I/O.

A recipe is `ready` when every line is covered, `almost` when 1-2 lines are short, `far` otherwise.
Ranking: fewest missing lines first, then recipes that use ingredients about to expire, then the
cheapest shopping top-up. Quantities matter: 200 g of rice does not cover a 400 g line.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from .costing import Line, line_cost, scale_qty

EXPIRING_DAYS = 5
ALMOST_MAX_MISSING = 2


@dataclass(frozen=True, slots=True)
class Missing:
    ingredient_id: str
    name: str
    unit: str
    qty: int  # still to buy, in base units
    cost: int


@dataclass(frozen=True, slots=True)
class Match:
    status: str  # ready | almost | far
    covered: int
    total: int
    missing: list[Missing]
    missing_cost: int
    uses_expiring: list[str]  # names of ingredients used that expire within EXPIRING_DAYS

    @property
    def rank(self) -> tuple[int, int, int]:
        return (len(self.missing), -len(self.uses_expiring), self.missing_cost)


def match_recipe(
    lines: Iterable[Line],
    base_servings: int,
    servings: int,
    have: Mapping[str, int],
    days_left: Mapping[str, int],
) -> Match:
    lines = list(lines)
    missing: list[Missing] = []
    expiring: list[str] = []
    for ln in lines:
        need = scale_qty(ln.qty, base_servings, servings)
        short = need - have.get(ln.ingredient_id, 0)
        if short > 0:
            missing.append(
                Missing(
                    ln.ingredient_id,
                    ln.name,
                    ln.unit,
                    short,
                    line_cost(short, ln.price, ln.pack_qty),
                )
            )
        elif days_left.get(ln.ingredient_id, EXPIRING_DAYS + 1) <= EXPIRING_DAYS:
            expiring.append(ln.name)
    status = "ready" if not missing else "almost" if len(missing) <= ALMOST_MAX_MISSING else "far"
    return Match(
        status,
        len(lines) - len(missing),
        len(lines),
        missing,
        sum(m.cost for m in missing),
        expiring,
    )
