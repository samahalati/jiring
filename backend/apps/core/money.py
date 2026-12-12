"""`Money`: an immutable value object holding an integer amount of Rials.

Why integers: floats cannot represent money exactly, and Iran's everyday unit (Toman)
is 10 Rials, so every amount fits an int without fractions. All arithmetic is exact and
`allocate` distributes remainders deterministically (largest-remainder), so a split
never creates or loses a single Rial.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self

MAX_RIALS = (
    10**13
)  # 1 trillion Toman: far above any real bill, far below int64 even when summed over many rows

_PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")


@dataclass(frozen=True, order=True, slots=True)
class Money:
    rials: int

    def __post_init__(self) -> None:
        if not isinstance(self.rials, int) or isinstance(self.rials, bool):
            raise TypeError("Money.rials must be an int")

    # --- constructors -------------------------------------------------------
    @classmethod
    def zero(cls) -> Self:
        return cls(0)

    @classmethod
    def from_toman(cls, toman: int) -> Self:
        return cls(toman * 10)

    # --- arithmetic ---------------------------------------------------------
    def __add__(self, other: Money) -> Money:
        return Money(self.rials + other.rials)

    def __sub__(self, other: Money) -> Money:
        return Money(self.rials - other.rials)

    def __neg__(self) -> Money:
        return Money(-self.rials)

    def __abs__(self) -> Money:
        return Money(abs(self.rials))

    def __bool__(self) -> bool:
        return self.rials != 0

    def __mul__(self, factor: int) -> Money:
        return Money(self.rials * factor)

    __rmul__ = __mul__

    @property
    def is_negative(self) -> bool:
        return self.rials < 0

    # --- splitting ----------------------------------------------------------
    def allocate(self, weights: list[int]) -> list[Money]:
        """Split into parts proportional to `weights`; the parts always sum to `self`.

        Uses the largest-remainder method; ties go to the earlier index so the result
        is deterministic. Negative amounts are allocated symmetrically.
        """
        if not weights or any(w < 0 for w in weights) or sum(weights) == 0:
            raise ValueError("weights must be non-empty, non-negative and not all zero")
        sign = -1 if self.rials < 0 else 1
        total, w_sum = abs(self.rials), sum(weights)
        shares = [total * w // w_sum for w in weights]
        remainders = [total * w % w_sum for w in weights]
        leftover = total - sum(shares)
        order = sorted(range(len(weights)), key=lambda i: (-remainders[i], i))
        for i in order[:leftover]:
            shares[i] += 1
        return [Money(sign * s) for s in shares]

    def split_evenly(self, parts: int) -> list[Money]:
        return self.allocate([1] * parts)

    # --- display ------------------------------------------------------------
    def format_toman(self, *, persian_digits: bool = True) -> str:
        """e.g. Money(125_000).format_toman() -> '۱۲٬۵۰۰ تومان' (rounded half away from zero)."""
        toman = (abs(self.rials) + 5) // 10 * (1 if self.rials >= 0 else -1)
        text = f"{toman:,}".replace(",", "٬")
        if persian_digits:
            text = text.translate(_PERSIAN_DIGITS)
        return f"{text} تومان"

    def __str__(self) -> str:
        return f"{self.rials} IRR"
