"""Demo catalogue: Iranian staples with 60 days of price history, and classic recipes.

PRICES ARE ILLUSTRATIVE DEMO DATA (round-ish figures, not a market quote): real prices arrive
through the price feed (`ASHPAZI_PRICE_FEED`, see providers.py). Idempotent.

    python manage.py seed_ashpazi
"""

from __future__ import annotations

import random
from argparse import ArgumentParser
from datetime import date, timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.ashpazi import services
from apps.ashpazi.models import Ingredient, Price, Recipe, RecipeLine
from apps.circles.models import Membership

G, ML, P = Ingredient.Unit.GRAM, Ingredient.Unit.ML, Ingredient.Unit.PIECE
# name, unit, pack_qty, price in Toman per pack (kilo / litre / piece)
CATALOG = [
    ("برنج ایرانی", G, 1000, 220_000), ("گوشت گوسفندی (خورشتی)", G, 1000, 650_000),
    ("مرغ", G, 1000, 120_000), ("گوشت چرخ‌کرده", G, 1000, 480_000),
    ("پیاز", G, 1000, 25_000), ("سیب‌زمینی", G, 1000, 30_000),
    ("گوجه‌فرنگی", G, 1000, 40_000), ("بادمجان", G, 1000, 45_000),
    ("سبزی خورشتی", G, 1000, 90_000), ("سبزی کوکو", G, 1000, 80_000),
    ("لوبیا قرمز", G, 1000, 130_000), ("لپه", G, 1000, 110_000),
    ("عدس", G, 1000, 100_000), ("رشته آش", G, 1000, 90_000),
    ("نخود", G, 1000, 95_000), ("کشک", G, 1000, 180_000),
    ("لیمو عمانی", G, 1000, 300_000), ("رب گوجه‌فرنگی", G, 1000, 140_000),
    ("روغن مایع", ML, 1000, 110_000), ("نمک", G, 1000, 10_000),
    ("زردچوبه", G, 1000, 250_000), ("تخم‌مرغ", P, 1, 6_000),
    ("لوبیا چشم‌بلبلی", G, 1000, 120_000), ("هویج", G, 1000, 20_000),
    ("اسفناج", G, 1000, 60_000), ("ماست", G, 1000, 70_000),
]  # fmt: skip
# title, servings, minutes, steps, [(ingredient, qty in base units)]
RECIPES = [
    ("قورمه‌سبزی", 4, 120, "گوشت را با پیاز سرخ کن، سبزی سرخ‌شده و لوبیا و لیمو را اضافه کن و ۲ ساعت بگذار جا بیفتد.",
     [("گوشت گوسفندی (خورشتی)", 400), ("سبزی خورشتی", 500), ("لوبیا قرمز", 100), ("پیاز", 200), ("لیمو عمانی", 20), ("روغن مایع", 60), ("برنج ایرانی", 400)]),
    ("کوکو سبزی", 4, 45, "سبزی ریز، تخم‌مرغ و ادویه را مخلوط کن و در ماهیتابه روغن‌داغ سرخ کن.",
     [("سبزی کوکو", 400), ("تخم‌مرغ", 6), ("روغن مایع", 80), ("نمک", 10)]),
    ("املت گوجه", 2, 15, "گوجه را در ماهیتابه نرم کن و تخم‌مرغ را روی آن بشکن.",
     [("گوجه‌فرنگی", 300), ("تخم‌مرغ", 4), ("روغن مایع", 20), ("نمک", 5)]),
    ("آش رشته", 6, 90, "حبوبات را بپز، سبزی و رشته را اضافه کن و با کشک و پیاز‌داغ سرو کن.",
     [("رشته آش", 150), ("لوبیا قرمز", 100), ("نخود", 100), ("عدس", 80), ("اسفناج", 300), ("پیاز", 200), ("کشک", 80), ("روغن مایع", 50)]),
    ("عدس‌پلو", 4, 60, "عدس را بپز و با برنج آبکش‌شده لایه‌لایه دم کن.",
     [("برنج ایرانی", 400), ("عدس", 150), ("پیاز", 200), ("روغن مایع", 60)]),
    ("خوراک مرغ و سیب‌زمینی", 4, 50, "مرغ و پیاز را سرخ کن، سیب‌زمینی و رب اضافه کن و بگذار بپزد.",
     [("مرغ", 700), ("سیب‌زمینی", 500), ("پیاز", 150), ("رب گوجه‌فرنگی", 40), ("روغن مایع", 40), ("زردچوبه", 5)]),
    ("کشک بادمجان", 4, 40, "بادمجان را سرخ کن و با کشک و پیاز‌داغ مخلوط کن.",
     [("بادمجان", 600), ("کشک", 100), ("پیاز", 150), ("روغن مایع", 100)]),
    ("کتلت", 5, 60, "گوشت چرخ‌کرده، سیب‌زمینی و پیاز را ورز بده و سرخ کن.",
     [("گوشت چرخ‌کرده", 400), ("سیب‌زمینی", 300), ("پیاز", 100), ("تخم‌مرغ", 2), ("روغن مایع", 100)]),
]  # fmt: skip


class Command(BaseCommand):
    help = "Seed ingredients (with price history) and public recipes."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--plan-circle",
            default="",
            help="also plan three dinners for the circle with this name",
        )

    @transaction.atomic
    def handle(self, *args: object, **opts: str) -> None:
        rng = random.Random(1405)  # same history every run
        now = timezone.now()
        by_name: dict[str, Ingredient] = {}
        for name, unit, pack, toman in CATALOG:
            ing, created = Ingredient.objects.get_or_create(
                name=name, defaults={"unit": unit, "pack_qty": pack}
            )
            by_name[name] = ing
            if created:  # ~60 days of gentle upward drift with noise, ending at today's price
                rows = []
                for days_ago in range(60, -1, -6):
                    factor = 1 - 0.0016 * days_ago + rng.uniform(-0.015, 0.015)
                    rows.append(
                        Price(
                            ingredient=ing,
                            rials=round(toman * 10 * factor / 1000) * 1000,
                            recorded_at=now - timedelta(days=days_ago),
                            source="demo",
                        )
                    )
                rows[-1].rials = toman * 10
                Price.objects.bulk_create(rows)
        for title, servings, minutes, steps, lines in RECIPES:
            recipe, created = Recipe.objects.get_or_create(
                circle=None,
                title=title,
                defaults={"base_servings": servings, "minutes": minutes, "steps": steps},
            )
            if created:
                RecipeLine.objects.bulk_create(
                    RecipeLine(recipe=recipe, ingredient=by_name[n], qty=q) for n, q in lines
                )
        if opts["plan_circle"]:
            self._plan_dinners(opts["plan_circle"])
        self.stdout.write(
            f"ashpazi: {Ingredient.objects.count()} ingredients, {Recipe.objects.filter(circle=None).count()} recipes"
        )

    @staticmethod
    def _plan_dinners(circle_name: str) -> None:
        owner = Membership.objects.filter(
            circle__name=circle_name, role=Membership.Role.OWNER
        ).first()
        if owner is None:
            return
        today = date.today()
        reza = Membership.objects.filter(circle=owner.circle, role=Membership.Role.MEMBER).first()
        stock = [  # who, ingredient, qty (g/ml/pieces), days until it expires
            (owner, "تخم‌مرغ", 6, 2), (owner, "گوجه‌فرنگی", 400, 4), (owner, "برنج ایرانی", 200, None),
            (reza, "روغن مایع", 500, None), (reza, "نمک", 500, None), (reza, "پیاز", 300, 6),
        ]  # fmt: skip
        for who, name, qty, days in stock:
            if who is not None:
                services.set_pantry_item(
                    who,
                    ingredient=Ingredient.objects.get(name=name),
                    qty=qty,
                    expires_on=today + timedelta(days=days) if days else None,
                )
        for offset, title in enumerate(["کوکو سبزی", "قورمه‌سبزی", "املت گوجه"]):
            recipe = Recipe.objects.get(circle=None, title=title)
            services.plan_meal(
                owner,
                day=date.today() + timedelta(days=offset),
                meal="dinner",
                recipe=recipe,
                servings=4,
            )
