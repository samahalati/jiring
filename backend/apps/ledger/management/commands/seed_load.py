"""Bulk-load a big circle for benchmarks: `manage.py seed_load --expenses 200000 --members 12`."""

from __future__ import annotations

import random
import uuid
from datetime import date, timedelta
from typing import Any

from django.core.management.base import BaseCommand, CommandParser
from django.db import transaction

from apps.accounts.models import User
from apps.circles.models import Circle, Membership
from apps.ledger.models import Category, Expense, ExpensePayer, ExpenseShare

CHUNK = 5000


class Command(BaseCommand):
    help = "Create one circle with N expenses using bulk inserts (benchmark / demo data)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("--expenses", type=int, default=100_000)
        parser.add_argument("--members", type=int, default=10)
        parser.add_argument("--seed", type=int, default=1)

    def handle(self, *_: Any, expenses: int, members: int, seed: int, **__: Any) -> None:
        rng = random.Random(seed)
        owner = User.objects.create_user(phone=f"+98912{rng.randrange(10**7):07d}")
        circle = Circle.objects.create(name=f"load-{expenses}", created_by=owner)
        people = [
            Membership(
                circle=circle,
                user=owner if i == 0 else None,
                guest_name="" if i == 0 else f"m{i}",
                role=Membership.Role.OWNER if i == 0 else Membership.Role.MEMBER,
            )
            for i in range(members)
        ]
        Membership.objects.bulk_create(people)
        ids = [m.pk for m in people]
        cats, start = [c.value for c in Category], date(2022, 1, 1)
        for lo in range(0, expenses, CHUNK):
            self._chunk(circle, ids, cats, start, rng, min(CHUNK, expenses - lo))
        self.stdout.write(f"circle={circle.pk} expenses={expenses} members={members}")

    @transaction.atomic
    def _chunk(
        self,
        circle: Circle,
        ids: list[uuid.UUID],
        cats: list[str],
        start: date,
        rng: random.Random,
        n: int,
    ) -> None:
        exps, payers, shares = [], [], []
        for _ in range(n):
            amount = rng.randrange(1, 500) * 10_000
            who = rng.sample(ids, k=rng.randint(2, min(5, len(ids))))
            e = Expense(
                circle=circle, description="خرج تصادفی", amount=amount, category=rng.choice(cats),
                spent_on=start + timedelta(days=rng.randrange(1500)), created_by_id=ids[0],
                split_kind="equal", split_input={"members": [str(w) for w in who]},
            )  # fmt: skip
            exps.append(e)
            payers.append(ExpensePayer(expense=e, member_id=rng.choice(who), amount=amount))
            base, extra = divmod(amount, len(who))
            shares += [
                ExpenseShare(expense=e, member_id=w, amount=base + (i < extra))
                for i, w in enumerate(who)
            ]
        Expense.objects.bulk_create(exps)
        ExpensePayer.objects.bulk_create(payers)
        ExpenseShare.objects.bulk_create(shares)
