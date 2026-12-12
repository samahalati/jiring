"""Time the hot read paths of a circle created by `seed_load`: `manage.py bench <circle-id>`."""

from __future__ import annotations

import resource
import statistics
import time
from collections.abc import Callable
from typing import Any

from django.core.cache import cache
from django.core.management.base import BaseCommand, CommandParser
from rest_framework.test import APIClient

from apps.circles.models import Circle, Membership
from apps.core.api import _encode_cursor
from apps.ledger import selectors
from apps.ledger.models import Expense


def ms(fn: Callable[[], Any], runs: int = 7) -> float:
    times = []
    for _ in range(runs):
        t = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t) * 1000)
    return statistics.median(times)


class Command(BaseCommand):
    help = "Benchmark paging, aggregates, cache and CSV streaming on a seeded circle."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("circle")

    def handle(self, *_: Any, circle: str, **__: Any) -> None:
        c = Circle.objects.get(pk=circle)
        owner = Membership.objects.get(circle=c, role=Membership.Role.OWNER).user
        api = APIClient(HTTP_HOST="localhost")
        api.force_authenticate(owner)
        url = f"/api/v1/circles/{c.pk}/expenses/"
        total = Expense.objects.filter(circle=c).count()

        order = ("-spent_on", "-created_at", "-id")
        at_depth = Expense.objects.filter(circle=c, voided_at__isnull=True).order_by(*order)[
            100_000
        ]
        deep = _encode_cursor([at_depth.spent_on, at_depth.created_at, at_depth.pk])
        rows: list[tuple[str, float]] = [
            (f"expenses first page ({total:,} rows)", ms(lambda: api.get(url))),
            ("expenses page ~100k rows deep (keyset)", ms(lambda: api.get(url, {"cursor": deep}))),
            (
                "same depth via OFFSET 100000 (baseline)",
                ms(
                    lambda: list(
                        Expense.objects.filter(circle=c).order_by(
                            "-spent_on", "-created_at", "-id"
                        )[100_000:100_050]
                    )
                ),
            ),
            ("expenses filtered by category", ms(lambda: api.get(url, {"category": "food"}))),
        ]
        cache.clear()
        rows.append(
            ("balances (cold: SQL aggregation)", ms(lambda: self._cold(selectors.balances, c), 3))
        )
        selectors.balances(c)
        rows.append(("balances (warm: cached by revision)", ms(lambda: selectors.balances(c))))
        rows.append(("summary (cold)", ms(lambda: self._cold(selectors.spending_summary, c), 3)))
        rows.append(("summary (warm)", ms(lambda: selectors.spending_summary(c))))

        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        start = time.perf_counter()
        res = api.get(f"{url}export.csv")
        chunks: Any = res.streaming_content  # type: ignore[attr-defined]
        size = sum(len(chunk) for chunk in chunks)
        secs = time.perf_counter() - start
        grew = (resource.getrusage(resource.RUSAGE_SELF).ru_maxrss - before) / 1024

        self.stdout.write(f"\n{'path':52} median ms")
        for name, t in rows:
            self.stdout.write(f"{name:52} {t:9.1f}")
        self.stdout.write(
            f"{'CSV export streamed':52} {secs * 1000:9.0f}"
            f"  ({size / 1e6:.1f} MB, peak RSS +{grew:.0f} MB)"
        )

    @staticmethod
    def _cold(fn: Callable[[Circle], Any], circle: Circle) -> None:
        cache.clear()
        fn(circle)
