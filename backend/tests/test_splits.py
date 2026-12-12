from uuid import uuid4

import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.core.exceptions import ValidationFailed
from apps.core.money import Money
from apps.ledger import settlement
from apps.ledger.splits import (
    EqualSplit,
    ExactSplit,
    Item,
    ItemizedSplit,
    PercentSplit,
    SharesSplit,
    build_split,
    split_kinds,
)

A, B, C = uuid4(), uuid4(), uuid4()


def total_of(shares: dict) -> int:
    return sum(m.rials for m in shares.values())


def test_equal_split_spreads_the_remainder() -> None:
    shares = EqualSplit((A, B, C)).compute(Money(100))
    assert sorted(s.rials for s in shares.values()) == [33, 33, 34]


def test_shares_and_percent() -> None:
    assert SharesSplit({A: 2, B: 1}).compute(Money(900)) == {A: Money(600), B: Money(300)}
    assert PercentSplit({A: 7000, B: 3000}).compute(Money(1000)) == {A: Money(700), B: Money(300)}
    with pytest.raises(ValidationFailed):
        PercentSplit({A: 5000, B: 3000}).compute(Money(1000))


def test_exact_must_add_up() -> None:
    assert ExactSplit({A: Money(400), B: Money(600)}).compute(Money(1000))[B] == Money(600)
    with pytest.raises(ValidationFailed):
        ExactSplit({A: Money(400), B: Money(500)}).compute(Money(1000))


def test_itemized_spreads_tax_and_tip_proportionally() -> None:
    receipt = ItemizedSplit((Item(Money(600), (A,)), Item(Money(300), (B,))))
    shares = receipt.compute(Money(1080))  # 900 of items + 180 tax/tip
    assert shares == {A: Money(720), B: Money(360)}


def test_itemized_shared_item_and_overshoot() -> None:
    shared = ItemizedSplit((Item(Money(1000), (A, B)),))
    assert shared.compute(Money(1000)) == {A: Money(500), B: Money(500)}
    with pytest.raises(ValidationFailed):
        shared.compute(Money(900))


def test_registry_builds_from_api_payloads() -> None:
    assert {"equal", "exact", "itemized", "percent", "shares"} <= set(split_kinds())
    strategy = build_split("equal", {"members": [str(A), str(B)]})
    assert total_of(strategy.compute(Money(101))) == 101
    with pytest.raises(ValidationFailed):
        build_split("nope", {})
    with pytest.raises(ValidationFailed):
        build_split("equal", {"members": ["not-a-uuid"]})


@given(total=st.integers(1, 10**11), weights=st.lists(st.integers(1, 50), min_size=1, max_size=9))
def test_every_strategy_conserves_the_total(total: int, weights: list[int]) -> None:
    ids = [uuid4() for _ in weights]
    assert (
        total_of(SharesSplit(dict(zip(ids, weights, strict=True))).compute(Money(total))) == total
    )
    assert total_of(EqualSplit(tuple(ids)).compute(Money(total))) == total


@given(
    amounts=st.lists(st.integers(1, 10**7), min_size=1, max_size=6),
    extra=st.integers(0, 10**6),
)
def test_itemized_conserves_the_total(amounts: list[int], extra: int) -> None:
    people = [uuid4() for _ in range(3)]
    items = tuple(Item(Money(a), tuple(people[: 1 + i % 3])) for i, a in enumerate(amounts))
    total = sum(amounts) + extra
    assert total_of(ItemizedSplit(items).compute(Money(total))) == total


# --- settlement ------------------------------------------------------------------------------
def test_settlement_example() -> None:
    plan = settlement.plan({A: Money(300), B: Money(-100), C: Money(-200)})
    assert {(t.sender, t.receiver, t.amount.rials) for t in plan} == {(B, A, 100), (C, A, 200)}


def test_settlement_rejects_unbalanced_books() -> None:
    with pytest.raises(ValueError, match="sum to zero"):
        settlement.plan({A: Money(1), B: Money(1)})


@given(raw=st.lists(st.integers(-(10**9), 10**9), min_size=1, max_size=15))
def test_settlement_zeroes_everyone_with_few_transfers(raw: list[int]) -> None:
    ids = [uuid4() for _ in raw]
    balances = dict(zip(ids, raw, strict=True))
    balances[ids[0]] -= sum(raw)  # force the books to balance
    plan = settlement.plan({k: Money(v) for k, v in balances.items()})
    after = dict(balances)
    for t in plan:
        assert t.amount.rials > 0 and t.sender != t.receiver
        after[t.sender] += t.amount.rials
        after[t.receiver] -= t.amount.rials
    assert all(v == 0 for v in after.values())
    assert len(plan) <= max(0, sum(1 for v in balances.values() if v) - 1)
