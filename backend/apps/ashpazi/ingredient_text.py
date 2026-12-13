"""Pure parsing of Persian ingredient lines ("۲ قاشق غذاخوری روغن") into catalogue quantities.

No Django, no I/O. Quantities land in the catalogue ingredient's own base unit (g / ml / piece).
Weight and volume are treated as 1:1 when the units differ (1 ml ≈ 1 g): a deliberate estimate,
flagged with `approx` so the UI can ask the user to check it. Anything unclear is returned as
unmatched instead of guessed, because a wrong quantity silently corrupts the cost.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass

MAX_QTY = 1_000_000
_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_LETTERS = str.maketrans({"ي": "ی", "ك": "ک", "ۀ": "ه", "ة": "ه", "‌": " ", "‏": " "})
_MARKS = re.compile(r"[ً-ٰٟـ]")  # tashkeel and tatweel
_PAREN = re.compile(r"[(（\[][^)）\]]*[)）\]]")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?(?:\s*/\s*\d+)?")

WORD_NUMBERS = {"نیم": 0.5, "نصف": 0.5, "یک": 1, "دو": 2, "سه": 3, "چهار": 4, "پنج": 5, "ده": 10}
# unit -> (kind, factor in g / ml / pieces)
UNITS: dict[str, tuple[str, float]] = {
    "کیلوگرم": ("mass", 1000), "کیلو": ("mass", 1000), "گرم": ("mass", 1),
    "میلی لیتر": ("vol", 1), "سی سی": ("vol", 1), "لیتر": ("vol", 1000),
    "قاشق غذا خوری": ("vol", 15), "قاشق غذاخوری": ("vol", 15), "قاشق چای خوری": ("vol", 5),
    "قاشق چایخوری": ("vol", 5), "قاشق مربا خوری": ("vol", 10), "قاشق مرباخوری": ("vol", 10),
    "قاشق": ("vol", 15), "پیمانه": ("vol", 250), "لیوان": ("vol", 250), "فنجان": ("vol", 100),
    "عدد": ("piece", 1), "دانه": ("piece", 1), "حبه": ("piece", 1), "تا": ("piece", 1),
}  # fmt: skip
_UNITS_LONGEST_FIRST = sorted(UNITS, key=len, reverse=True)


def normalize(text: str) -> str:
    """Latin digits, Persian letters, no ZWNJ / diacritics / extra spaces: one comparable form."""
    text = _MARKS.sub("", text.translate(_DIGITS).translate(_LETTERS)).lower()
    return " ".join(text.split())


@dataclass(frozen=True, slots=True)
class CatalogueItem:
    id: str
    name: str
    unit: str  # g | ml | piece

    @property
    def key(self) -> str:
        return normalize(_PAREN.sub(" ", self.name))


@dataclass(frozen=True, slots=True)
class ParsedLine:
    text: str
    ingredient: CatalogueItem | None = None
    qty: int | None = None
    approx: bool = False
    reason: str = ""  # why it is unmatched: no_ingredient | no_quantity | unit_mismatch


def _read_number(text: str) -> tuple[float, int] | None:
    """The first quantity in `text` and where it ends: 2, 1.5, 1/2, 1 1/2 or a word like نیم."""
    m = _NUMBER.search(text)
    if m is None:
        for word, value in WORD_NUMBERS.items():
            hit = re.search(rf"(?:^| ){word}(?= |$)", text)
            if hit:
                return float(value), hit.end()
        return None
    raw = m.group().replace(",", ".").replace(" ", "")
    end = m.end()
    if "/" in raw:
        a, _, b = raw.partition("/")
        value = float(a) / float(b) if float(b) else 0.0
    else:
        value = float(raw)
        frac = re.match(r"\s+(\d+)\s*/\s*(\d+)", text[end:])  # "1 1/2"
        if frac and int(frac.group(2)):
            value += int(frac.group(1)) / int(frac.group(2))
            end += frac.end()
    return value, end


def _read_unit(text: str) -> tuple[str, float] | None:
    rest = text.strip()
    for unit in _UNITS_LONGEST_FIRST:
        if rest.startswith(unit) and (len(rest) == len(unit) or rest[len(unit)] == " "):
            return UNITS[unit]
    return None


def _to_base(number: float, unit: tuple[str, float] | None, target: str) -> tuple[int, bool] | str:
    """`number` of `unit` in the target's base unit: (qty, approx) or the reason it cannot be."""
    if unit is None:
        kind, factor = ("piece", 1.0) if target == "piece" else ("", 0.0)
        if not kind:
            return (
                "no_quantity"  # "2 tomatoes" is only a quantity for ingredients counted in pieces
            )
    else:
        kind, factor = unit
    if (kind == "piece") != (target == "piece"):
        return "unit_mismatch"
    approx = (kind == "vol" and target == "g") or (kind == "mass" and target == "ml")
    qty = round(number * factor)
    return (max(1, min(qty, MAX_QTY)), approx)


def find_ingredient(text: str, catalogue: Iterable[CatalogueItem]) -> CatalogueItem | None:
    padded = f" {normalize(text)} "
    hits = [c for c in catalogue if c.key and f" {c.key} " in padded]
    return max(hits, key=lambda c: len(c.key), default=None)


def parse_line(text: str, catalogue: Iterable[CatalogueItem]) -> ParsedLine:
    norm = normalize(text)
    item = find_ingredient(norm, catalogue)
    if item is None:
        return ParsedLine(text, reason="no_ingredient")
    num = _read_number(norm)
    if num is None or num[0] <= 0:
        return ParsedLine(text, item, reason="no_quantity")
    base = _to_base(num[0], _read_unit(norm[num[1] :]), item.unit)
    if isinstance(base, str):
        return ParsedLine(text, item, reason=base)
    return ParsedLine(text, item, qty=base[0], approx=base[1])


def parse_lines(texts: Iterable[str], catalogue: list[CatalogueItem]) -> list[ParsedLine]:
    """Parse every line; two lines for the same ingredient are added together."""
    merged: dict[str, ParsedLine] = {}
    rest: list[ParsedLine] = []
    for text in texts:
        line = parse_line(text, catalogue)
        if line.ingredient is None or line.qty is None:
            rest.append(line)
        elif (prev := merged.get(line.ingredient.id)) is None:
            merged[line.ingredient.id] = line
        else:
            qty = min((prev.qty or 0) + line.qty, MAX_QTY)
            merged[line.ingredient.id] = ParsedLine(
                prev.text, prev.ingredient, qty, prev.approx or line.approx
            )
    return [*merged.values(), *rest]
