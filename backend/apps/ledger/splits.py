"""Split strategies (Strategy pattern + registry). Pure domain code: no Django, no I/O.

A strategy answers one question: "who owes how much of `total`?". Every strategy guarantees the
shares sum to exactly `total`. New ways to split are added with `@register`, no caller changes
(open/closed). `build_split` turns an API payload into a strategy.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol
from uuid import UUID

from apps.core.exceptions import ValidationFailed
from apps.core.money import Money

Shares = dict[UUID, Money]


class SplitStrategy(Protocol):
    def compute(self, total: Money) -> Shares: ...


def _fail(message: str) -> ValidationFailed:
    return ValidationFailed(message, code="invalid_split")


def _weighted(total: Money, weights: Mapping[UUID, int]) -> Shares:
    if not weights or sum(weights.values()) <= 0 or min(weights.values()) < 0:
        raise _fail("وزن‌های تقسیم معتبر نیست")
    return dict(zip(weights, total.allocate(list(weights.values())), strict=True))


@dataclass(frozen=True)
class EqualSplit:
    members: tuple[UUID, ...]

    def compute(self, total: Money) -> Shares:
        return _weighted(total, dict.fromkeys(self.members, 1))


@dataclass(frozen=True)
class SharesSplit:
    """Weighted parts, e.g. 2 nights vs 1 night, or a couple counted as 2."""

    shares: Mapping[UUID, int]

    def compute(self, total: Money) -> Shares:
        return _weighted(total, self.shares)


@dataclass(frozen=True)
class PercentSplit:
    """Percentages in basis points (10000 = 100%) so no float ever touches money."""

    bps: Mapping[UUID, int]

    def compute(self, total: Money) -> Shares:
        if sum(self.bps.values()) != 10_000:
            raise _fail("مجموع درصدها باید ۱۰۰ باشد")
        return _weighted(total, self.bps)


@dataclass(frozen=True)
class ExactSplit:
    amounts: Mapping[UUID, Money]

    def compute(self, total: Money) -> Shares:
        if sum(a.rials for a in self.amounts.values()) != total.rials:
            raise _fail("مجموع سهم‌ها با مبلغ کل برابر نیست")
        return dict(self.amounts)


@dataclass(frozen=True)
class Item:
    amount: Money
    members: tuple[UUID, ...]


@dataclass(frozen=True)
class ItemizedSplit:
    """A receipt: each item is shared by its own people; whatever is left of the total
    (tax, tip, delivery) is spread proportionally to what each person ordered."""

    items: tuple[Item, ...]

    def compute(self, total: Money) -> Shares:
        subtotal = sum(i.amount.rials for i in self.items)
        if not self.items or subtotal > total.rials:
            raise _fail("جمع آیتم‌ها از مبلغ کل بیشتر است")
        owed: dict[UUID, int] = {}
        for item in self.items:
            for member, part in zip(
                item.members, item.amount.split_evenly(len(item.members)), strict=True
            ):
                owed[member] = owed.get(member, 0) + part.rials
        extras = Money(total.rials - subtotal)
        if not extras:
            return {m: Money(v) for m, v in owed.items()}
        bonus = _weighted(extras, owed)
        return {m: Money(v) + bonus[m] for m, v in owed.items()}


# --- registry ---------------------------------------------------------------------------------
Builder = Callable[[dict[str, Any]], SplitStrategy]
_REGISTRY: dict[str, Builder] = {}


def register(kind: str) -> Callable[[Builder], Builder]:
    def deco(builder: Builder) -> Builder:
        _REGISTRY[kind] = builder
        return builder

    return deco


def _ids(raw: Any) -> tuple[UUID, ...]:
    try:
        return tuple(UUID(str(x)) for x in raw)
    except (TypeError, ValueError) as exc:
        raise _fail("شناسه‌ی عضو نامعتبر است") from exc


def _mapping(raw: Any, cast: Callable[[Any], Any]) -> dict[UUID, Any]:
    try:
        return {UUID(str(k)): cast(v) for k, v in dict(raw).items()}
    except (TypeError, ValueError) as exc:
        raise _fail("ساختار تقسیم نامعتبر است") from exc


@register("equal")
def _equal(p: dict[str, Any]) -> SplitStrategy:
    return EqualSplit(_ids(p.get("members", ())))


@register("shares")
def _shares(p: dict[str, Any]) -> SplitStrategy:
    return SharesSplit(_mapping(p.get("shares"), int))


@register("percent")
def _percent(p: dict[str, Any]) -> SplitStrategy:
    return PercentSplit(_mapping(p.get("bps"), int))


@register("exact")
def _exact(p: dict[str, Any]) -> SplitStrategy:
    return ExactSplit(_mapping(p.get("amounts"), lambda v: Money(int(v))))


@register("itemized")
def _itemized(p: dict[str, Any]) -> SplitStrategy:
    try:
        return ItemizedSplit(
            tuple(Item(Money(int(i["amount"])), _ids(i["members"])) for i in p.get("items", ()))
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise _fail("آیتم‌های فاکتور نامعتبر است") from exc


def build_split(kind: str, payload: dict[str, Any]) -> SplitStrategy:
    try:
        return _REGISTRY[kind](payload)
    except KeyError as exc:
        raise _fail(f"نوع تقسیم ناشناخته: {kind}") from exc


def split_kinds() -> list[str]:
    return sorted(_REGISTRY)
