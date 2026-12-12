import pytest
from hypothesis import given
from hypothesis import strategies as st

from apps.core.money import Money


def test_toman_is_ten_rials() -> None:
    assert Money.from_toman(125_000) == Money(1_250_000)


def test_format_toman_uses_persian_digits_and_grouping() -> None:
    assert Money(1_250_000).format_toman() == "۱۲۵٬۰۰۰ تومان"
    assert Money(1_250_000).format_toman(persian_digits=False) == "125٬000 تومان"


def test_arithmetic_is_exact() -> None:
    assert Money(10) + Money(5) - Money(3) == Money(12)
    assert -Money(7) == Money(-7)
    assert abs(Money(-7)) == Money(7)


def test_rejects_non_int() -> None:
    with pytest.raises(TypeError):
        Money(1.5)  # type: ignore[arg-type]


def test_split_evenly_gives_remainder_to_first_parts() -> None:
    assert [m.rials for m in Money(100).split_evenly(3)] == [34, 33, 33]


def test_allocate_by_weights() -> None:
    assert [m.rials for m in Money(1000).allocate([1, 2, 7])] == [100, 200, 700]


@pytest.mark.parametrize("weights", [[], [0, 0], [-1, 2]])
def test_allocate_rejects_bad_weights(weights: list[int]) -> None:
    with pytest.raises(ValueError, match="weights"):
        Money(10).allocate(weights)


@given(
    amount=st.integers(-(10**12), 10**12),
    weights=st.lists(st.integers(0, 1000), min_size=1, max_size=12).filter(lambda w: sum(w) > 0),
)
def test_allocate_never_creates_or_loses_money(amount: int, weights: list[int]) -> None:
    parts = Money(amount).allocate(weights)
    assert sum(p.rials for p in parts) == amount
    assert len(parts) == len(weights)
    for part, w in zip(parts, weights, strict=True):
        if w == 0:
            assert part.rials == 0


@given(amount=st.integers(0, 10**12), n=st.integers(1, 50))
def test_even_split_differs_by_at_most_one_rial(amount: int, n: int) -> None:
    rials = [p.rials for p in Money(amount).split_evenly(n)]
    assert max(rials) - min(rials) <= 1
