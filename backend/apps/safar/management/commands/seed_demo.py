"""Idempotent demo data: four people, one circle with every role, expenses in several split modes,
a pending settlement and a Nowruz trip whose villa is already shared into the ledger.

    python manage.py seed_demo      # then log in with 09120000001 and the demo OTP code
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.circles.models import Circle, Membership
from apps.circles.services import create_circle
from apps.core.money import Money
from apps.ledger import recurring
from apps.ledger import services as ledger
from apps.safar import nowruz, services
from apps.safar.models import ItineraryItem, PackingItem, Reservation

PEOPLE = [
    ("09120000001", "علی", Membership.Role.OWNER),
    ("09120000002", "سارا", Membership.Role.ADMIN),
    ("09120000003", "رضا", Membership.Role.MEMBER),
    ("09120000004", "مریم", Membership.Role.VIEWER),
]
TOMAN = 10  # rials


class Command(BaseCommand):
    help = "Create (or reuse) the demo circle. Safe to run repeatedly."

    @transaction.atomic
    def handle(self, *_args: Any, **_opts: Any) -> None:
        users = [
            User.objects.filter(phone=f"+98{p[1:]}").first()
            or User.objects.create_user(phone=f"+98{p[1:]}", display_name=name)
            for p, name, _role in PEOPLE
        ]
        if Circle.objects.filter(created_by=users[0], name="خانه‌ی مشترک").exists():
            self.stdout.write("demo data already present")
            return
        circle = create_circle(owner=users[0], name="خانه‌ی مشترک")
        for user, (_phone, _name, role) in zip(users[1:], PEOPLE[1:], strict=True):
            Membership.objects.create(circle=circle, user=user, role=role)
        ali, sara, reza, maryam = (Membership.objects.get(circle=circle, user=u) for u in users)
        everyone = [str(m.pk) for m in (ali, sara, reza, maryam)]

        def spend(who: Membership, what: str, toman: int, cat: str, **split: Any) -> None:
            ledger.add_expense(
                who, description=what, amount=Money(toman * TOMAN), category=cat,
                spent_on=date.today(), **({"split_input": {"members": everyone}} | split),
            )  # fmt: skip

        spend(ali, "اجاره‌ی ماه", 12_000_000, "bills")
        spend(sara, "خرید هفتگی", 1_850_000, "shopping")
        spend(reza, "شام پیتزا", 940_000, "food")
        net = {"shares": {str(ali.pk): 2, str(sara.pk): 1, str(reza.pk): 1}}
        spend(ali, "اینترنت", 450_000, "bills", split_kind="shares", split_input=net)
        taxi = {str(sara.pk): 100_000 * TOMAN, str(ali.pk): 500_000 * TOMAN}
        spend(
            sara,
            "تاکسی فرودگاه",
            600_000,
            "transport",
            split_kind="exact",
            split_input={"amounts": taxi},
        )
        ledger.record_settlement(
            reza, sender_id=reza.pk, receiver_id=ali.pk, amount=Money(300_000 * TOMAN)
        )

        recurring.create(
            ali, description="اجاره‌ی ماهانه", amount=Money(12_000_000 * TOMAN), unit="month",
            calendar="jalali", first_due=date.today() + timedelta(days=3),
            split_input={"members": everyone},
        )  # fmt: skip

        year = nowruz.upcoming_year(date.today())
        window = nowruz.windows(year)[2]
        trip = services.create_trip(
            ali, title="نوروز در شمال", destination="رامسر", kind="shomal",
            start_date=window.start, end_date=window.end, budget=30_000_000 * TOMAN,
        )  # fmt: skip
        for day_offset, kind, title, place, cost in [
            (0, "move", "حرکت از تهران", "میدان آزادی", 800_000),
            (0, "stay", "تحویل ویلا", "رامسر", 0),
            (1, "sight", "تله‌کابین رامسر", "تله‌کابین رامسر", 1_200_000),
            (2, "food", "ناهار محلی", "رامسر", 1_500_000),
        ]:
            day = date.fromordinal(window.start.toordinal() + day_offset)
            services.save_child(ali, trip, ItineraryItem, {
                "day": day, "kind": kind, "title": title, "place": place, "est_cost": cost * TOMAN,
            })  # fmt: skip
        PackingItem.objects.filter(trip=trip, title__startswith="لباس شنا").update(assignee=sara)
        PackingItem.objects.filter(trip=trip, title__startswith="کارت ملی").update(done=True)
        services.create_poll(
            sara, trip, question="کدام روز برگردیم؟", options=["۱۲ فروردین", "۱۳ فروردین"]
        )
        villa = services.save_child(ali, trip, Reservation, {
            "kind": "hotel", "title": "ویلا ۴ نفره", "code": "VL-4821", "date": window.start,
            "amount": 18_000_000 * TOMAN,
        })  # fmt: skip
        services.share_reservation_cost(ali, villa)
        services.save_child(
            ali,
            trip,
            Reservation,
            {"kind": "car", "title": "کرایه‌ی ماشین", "amount": 3_200_000 * TOMAN},
        )
        call_command(
            "seed_ashpazi", plan_circle=circle.name, stdout=self.stdout
        )  # string call: no import
        self.stdout.write(
            self.style.SUCCESS("demo ready: log in as 09120000001..04 (owner/admin/member/viewer)")
        )
