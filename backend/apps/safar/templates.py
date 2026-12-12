"""Packing-list templates per trip kind. A registry (open for extension, like split strategies)."""

from __future__ import annotations

from .models import Trip

COMMON = [
    ("کارت ملی و شناسنامه", 1),
    ("شارژر و پاوربانک", 1),
    ("داروهای شخصی", 1),
    ("پول نقد و کارت بانکی", 1),
    ("لباس به‌اندازه‌ی شب‌ها", 1),
    ("کیسه‌ی زباله", 3),
]

BY_KIND: dict[str, list[tuple[str, int]]] = {
    Trip.Kind.SHOMAL: [
        ("لباس شنا", 1),
        ("کرم ضدآفتاب", 1),
        ("کفش آب", 1),
        ("بارانی و چتر", 1),
        ("دفع پشه", 1),
        ("حوله‌ی ساحلی", 1),
    ],
    Trip.Kind.KAVIR: [
        ("کلاه و عینک آفتابی", 1),
        ("آب اضافه", 6),
        ("چادر و کیسه‌خواب", 1),
        ("لباس گرم برای شب", 1),
        ("چراغ‌قوه", 1),
        ("کرم مرطوب‌کننده", 1),
    ],
    Trip.Kind.KUH: [
        ("کفش کوهنوردی", 1),
        ("لباس لایه‌لایه", 1),
        ("چراغ پیشانی", 1),
        ("کیسه‌ی کمک‌های اولیه", 1),
        ("عصای کوهنوردی", 1),
        ("خوراکی انرژی‌زا", 1),
    ],
    Trip.Kind.SHAHR: [("کفش راحت", 1), ("کیف کوچک روزانه", 1), ("نقشه‌ی آفلاین", 1)],
    Trip.Kind.OTHER: [],
}


def suggest(kind: str) -> list[tuple[str, int]]:
    return [*COMMON, *BY_KIND.get(kind, [])]
