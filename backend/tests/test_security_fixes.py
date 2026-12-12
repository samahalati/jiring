"""Regression tests for findings of the security review."""

import datetime as dt

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.money import Money
from apps.core.validation import csv_cell
from apps.ledger import services as ledger
from apps.safar import ics
from apps.safar import services as safar
from apps.safar.models import ItineraryItem

pytestmark = pytest.mark.django_db


def test_csv_cell_neutralises_formula_triggers() -> None:
    for evil in ["=1+1", "+1", "-1+1", "@SUM(A1)", "\t=1", "\r=1"]:
        assert csv_cell(evil) == "'" + evil
    assert csv_cell("خرید نان") == "خرید نان"
    assert csv_cell(120) == 120 and csv_cell(-5) == -5  # numbers stay numbers


def test_expense_export_cannot_carry_a_formula(user) -> None:
    circle = circles.create_circle(owner=user, name="c")
    me = Membership.objects.get(circle=circle, user=user)
    ledger.add_expense(
        me,
        description='=HYPERLINK("https://evil.example","x")',
        amount=Money(1000),
        split_input={"members": [str(me.pk)]},
    )
    client = APIClient()
    client.force_authenticate(user)
    body = b"".join(
        client.get(reverse("expense-export", args=[circle.pk])).streaming_content
    ).decode()
    assert "'=HYPERLINK" in body and ",=HYPERLINK" not in body and '"=HYPERLINK' not in body


def test_ics_text_cannot_start_a_new_content_line(user) -> None:
    circle = circles.create_circle(owner=user, name="c")
    me = Membership.objects.get(circle=circle, user=user)
    trip = safar.create_trip(
        me,
        title="t",
        kind="shomal",
        start_date=dt.date(2026, 3, 21),
        end_date=dt.date(2026, 3, 22),
        budget=None,
    )
    safar.save_child(
        me,
        trip,
        ItineraryItem,
        {"day": dt.date(2026, 3, 21), "title": "a\rBEGIN:VALARM\r\nACTION:EMAIL\x0bX"},
    )
    text = ics.trip_calendar(trip, dt.datetime(2026, 1, 1, tzinfo=dt.UTC))
    assert "\r\nBEGIN:VALARM" not in text and "\nACTION:EMAIL" not in text
    assert text.count("\r") == text.count("\r\n") and "\r\r" not in text  # CR only as part of CRLF
    assert [line for line in text.split("\r\n") if line.startswith(("BEGIN:", "ACTION"))].count(
        "BEGIN:VEVENT"
    ) == 2
