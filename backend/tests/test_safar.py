import datetime as dt

import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.events import dispatch_pending
from apps.core.exceptions import Conflict, PermissionDenied, ValidationFailed
from apps.ledger import selectors as ledger
from apps.notifications.models import Notification
from apps.safar import nowruz, selectors, services
from apps.safar.models import ItineraryItem, PackingItem, Reservation, Trip
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
R = Membership.Role


@pytest.fixture
def team(user):
    circle = circles.create_circle(owner=user, name="سفر")
    make = lambda role: Membership.objects.create(circle=circle, user=UserFactory(), role=role)  # noqa: E731
    return {
        "owner": Membership.objects.get(circle=circle, user=user),
        "member": make(R.MEMBER),
        "viewer": make(R.VIEWER),
    }


@pytest.fixture
def trip(team) -> Trip:
    return services.create_trip(
        team["owner"], title="شمال", kind="shomal",
        start_date=dt.date(2026, 3, 21), end_date=dt.date(2026, 3, 25), budget=50_000_000,
    )  # fmt: skip


def test_nowruz_dates_are_correct_for_known_years() -> None:
    assert nowruz.overview(1403)["new_year"] == dt.date(2024, 3, 20)
    assert nowruz.overview(1404)["new_year"] == dt.date(2025, 3, 21)
    assert nowruz.overview(1405)["new_year"] == dt.date(2026, 3, 21)
    assert nowruz.holidays(1405)[-1] == dt.date(2026, 4, 2)  # Sizdah Bedar (13 Farvardin)
    assert [w.days for w in nowruz.windows(1405)] == [4, 4, 13]


def test_upcoming_year_rolls_over_after_sizdah() -> None:
    assert nowruz.upcoming_year(dt.date(2026, 3, 1)) == 1405
    assert nowruz.upcoming_year(dt.date(2026, 4, 2)) == 1405  # last holiday still "this" Nowruz
    assert nowruz.upcoming_year(dt.date(2026, 4, 3)) == 1406


def test_create_trip_seeds_packing_list_from_template(trip: Trip) -> None:
    titles = set(trip.packing.values_list("title", flat=True))
    assert "لباس شنا" in titles and "کارت ملی و شناسنامه" in titles  # kind-specific + common


def test_trip_rejects_reversed_dates(team) -> None:
    with pytest.raises(ValidationFailed):
        services.create_trip(
            team["owner"], title="x", start_date=dt.date(2026, 3, 5), end_date=dt.date(2026, 3, 1)
        )


def test_itinerary_day_must_fall_inside_the_trip(team, trip) -> None:
    ok = {"day": dt.date(2026, 3, 22), "title": "ساحل", "kind": "sight", "est_cost": 0}
    assert services.save_child(team["member"], trip, ItineraryItem, ok).pk
    with pytest.raises(ValidationFailed):
        services.save_child(
            team["member"], trip, ItineraryItem, {**ok, "day": dt.date(2026, 4, 30)}
        )


def test_viewer_can_read_but_not_edit_trips(team, trip) -> None:
    with pytest.raises(PermissionDenied):
        services.save_child(team["viewer"], trip, PackingItem, {"title": "x"})
    with pytest.raises(PermissionDenied):
        services.create_poll(team["viewer"], trip, question="کجا؟", options=["الف", "ب"])
    client = APIClient()
    client.force_authenticate(team["viewer"].user)
    assert client.get(reverse("trip-detail", args=[trip.circle_id, trip.pk])).status_code == 200


def test_only_admins_delete_trips(team, trip) -> None:
    with pytest.raises(PermissionDenied):
        services.delete_trip(team["member"], trip)
    services.delete_trip(team["owner"], trip)
    assert not Trip.objects.filter(pk=trip.pk).exists()


def test_poll_single_choice_replaces_vote_and_closes(team, trip) -> None:
    poll = services.create_poll(
        team["owner"], trip, question="کدام شهر؟", options=["رامسر", "بابلسر", "رامسر"]
    )
    assert poll.options.count() == 2  # duplicates collapse
    a, b = list(poll.options.all())
    services.vote(team["member"], poll, [a.pk])
    services.vote(team["member"], poll, [b.pk])  # changes mind: replaces, never double counts
    counts = {o.label: o.votes.count() for o in selectors.get_poll(trip, poll.pk).options.all()}
    assert sorted(counts.values()) == [0, 1]
    with pytest.raises(ValidationFailed):
        services.vote(team["member"], poll, [a.pk, b.pk])  # single-choice poll
    services.close_poll(team["owner"], poll)
    with pytest.raises(Conflict):
        services.vote(team["member"], poll, [a.pk])


def test_vote_for_option_of_another_poll_is_rejected(team, trip) -> None:
    p1 = services.create_poll(team["owner"], trip, question="الف؟", options=["۱", "۲"])
    p2 = services.create_poll(team["owner"], trip, question="ب؟", options=["۳", "۴"])
    with pytest.raises(ValidationFailed):
        services.vote(team["member"], p1, [p2.options.first().pk])


def test_reservation_cost_becomes_a_tagged_ledger_expense_exactly_once(team, trip) -> None:
    villa = services.save_child(
        team["owner"],
        trip,
        Reservation,
        {"kind": "hotel", "title": "ویلا", "amount": 30_000_000, "date": dt.date(2026, 3, 21)},
    )
    shared = services.share_reservation_cost(team["owner"], villa)
    assert shared.expense.tag == trip.tag and shared.expense.shares.count() == 3
    with pytest.raises(Conflict):
        services.share_reservation_cost(team["owner"], villa)
    with pytest.raises(Conflict):
        services.save_child(
            team["owner"], trip, Reservation, {"amount": 1}, shared
        )  # locked once booked in the ledger

    s = selectors.summary(trip)
    assert s["actual"] == 30_000_000 == ledger.spent_with_tag(trip.circle, trip.tag)
    assert s["remaining"] == 20_000_000 and s["over_budget"] is False


def test_voiding_the_ledger_expense_frees_the_budget(team, trip) -> None:
    from apps.ledger import services as ledger_services

    villa = services.save_child(
        team["owner"], trip, Reservation, {"title": "ویلا", "amount": 60_000_000}
    )
    expense = services.share_reservation_cost(team["owner"], villa).expense
    assert selectors.summary(trip)["over_budget"] is True
    ledger_services.void_expense(team["owner"], expense)
    assert selectors.summary(trip)["actual"] == 0


def test_trip_with_ledger_money_cannot_be_deleted(team, trip) -> None:
    villa = services.save_child(team["owner"], trip, Reservation, {"title": "ویلا", "amount": 1000})
    services.share_reservation_cost(team["owner"], villa)
    with pytest.raises(Conflict):
        services.delete_trip(team["owner"], trip)


def test_members_are_notified_about_new_trips_and_polls(team, trip) -> None:
    services.create_poll(team["owner"], trip, question="کی بریم؟", options=["صبح", "عصر"])
    dispatch_pending()
    kinds = set(
        Notification.objects.filter(user=team["member"].user).values_list("kind", flat=True)
    )
    assert {"trip_created", "poll_created"} <= kinds
    assert not Notification.objects.filter(user=team["owner"].user, kind="trip_created").exists()


def test_api_roundtrip_and_schema_shape(team, trip) -> None:
    client = APIClient()
    client.force_authenticate(team["member"].user)
    base = reverse("trip-detail", args=[trip.circle_id, trip.pk])
    assert client.get(base).data["summary"]["packing_total"] > 0

    url = reverse("itinerary-list", args=[trip.circle_id, trip.pk])
    res = client.post(
        url,
        {"day": "2026-03-22", "title": "کاخ", "est_cost": 500000, "lat": 36.9, "lng": 50.67},
        format="json",
    )
    assert res.status_code == 201
    assert client.get(url).data[0]["title"] == "کاخ"
    detail = reverse("itinerary-detail", args=[trip.circle_id, trip.pk, res.data["id"]])
    assert client.patch(detail, {"est_cost": 700000}, format="json").data["est_cost"] == 700000
    assert client.delete(detail).status_code == 204

    poll = client.post(
        reverse("poll-list", args=[trip.circle_id, trip.pk]),
        {"question": "غذا؟", "options": ["کباب", "ماهی"]},
        format="json",
    )
    opt = poll.data["options"][0]["id"]
    voted = client.post(
        reverse("poll-vote", args=[trip.circle_id, trip.pk, poll.data["id"]]),
        {"option_ids": [opt]},
        format="json",
    )
    assert voted.data["my_votes"] == [opt]

    assert client.get(reverse("nowruz"), {"year": 1405}).data["new_year"] == "2026-03-21"
    assert client.get(reverse("nowruz"), {"year": "abc"}).status_code == 422


def test_outsiders_cannot_see_the_trip(trip) -> None:
    client = APIClient()
    client.force_authenticate(UserFactory())
    assert client.get(reverse("trip-detail", args=[trip.circle_id, trip.pk])).status_code == 404


def test_summary_query_count_is_constant(team, trip, django_assert_max_num_queries) -> None:
    for i in range(20):
        services.save_child(
            team["owner"],
            trip,
            ItineraryItem,
            {"day": dt.date(2026, 3, 22), "title": f"x{i}", "est_cost": 10},
        )
    with django_assert_max_num_queries(5):
        selectors.summary(trip)


def test_editing_a_trip_expense_keeps_its_trip_tag(team, trip) -> None:
    from apps.ledger import services as ledger_services

    villa = services.save_child(
        team["owner"], trip, Reservation, {"title": "ویلا", "amount": 9_000}
    )
    expense = services.share_reservation_cost(team["owner"], villa).expense
    edited = ledger_services.edit_expense(team["owner"], expense, description="ویلای لب دریا")
    assert edited.tag == trip.tag
    assert ledger.spent_with_tag(trip.circle, trip.tag) == 9_000  # still counted, once


def test_summary_tells_who_paid_for_the_trip(team, trip) -> None:
    villa = services.save_child(
        team["owner"], trip, Reservation, {"title": "ویلا", "amount": 9_000}
    )
    services.share_reservation_cost(team["member"], villa)
    paid = selectors.summary(trip)["paid_by"]
    assert [(str(r["member"]), r["total"]) for r in paid] == [(str(team["member"].pk), 9_000)]


def test_expense_list_can_be_filtered_by_trip_tag(team, trip) -> None:
    villa = services.save_child(
        team["owner"], trip, Reservation, {"title": "ویلا", "amount": 9_000}
    )
    services.share_reservation_cost(team["owner"], villa)
    client = APIClient()
    client.force_authenticate(team["owner"].user)
    url = reverse("expense-list", args=[trip.circle_id])
    assert len(client.get(url, {"tag": trip.tag}).data["results"]) == 1
    assert client.get(url, {"tag": "trip:other"}).data["results"] == []
    assert client.get(url).data["results"][0]["tag"] == trip.tag


def test_ics_export_is_valid_escaped_and_folded(team, trip) -> None:
    services.save_child(
        team["owner"], trip, ItineraryItem,
        {"day": dt.date(2026, 3, 22), "title": "کاخ; ساحل, شب\nخوش " + "x" * 90, "place": "رامسر"},
    )  # fmt: skip
    client = APIClient()
    client.force_authenticate(team["viewer"].user)
    res = client.get(reverse("trip-calendar", args=[trip.circle_id, trip.pk]))
    assert res.status_code == 200 and res["Content-Type"].startswith("text/calendar")
    text = res.content.decode()
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert text.count("BEGIN:VEVENT") == text.count("END:VEVENT") == 2
    assert "DTSTART;VALUE=DATE:20260321" in text and "DTEND;VALUE=DATE:20260326" in text
    assert all(len(line.encode()) <= 75 for line in text.split("\r\n"))
    unfolded = text.replace("\r\n ", "")
    bs = chr(92)
    assert all(bs + c in unfolded for c in ";,n")


def test_poll_can_be_deleted_by_author_or_admin_only(team, trip) -> None:
    mine = services.create_poll(team["member"], trip, question="؟", options=["الف", "ب"])
    other = services.create_poll(team["owner"], trip, question="؟؟", options=["الف", "ب"])
    with pytest.raises(PermissionDenied):
        services.delete_poll(team["member"], other)
    services.delete_poll(team["member"], mine)
    services.delete_poll(team["owner"], other)
    assert not trip.polls.exists()
    with pytest.raises(PermissionDenied):
        services.delete_poll(
            team["viewer"],
            services.create_poll(team["owner"], trip, question="؟", options=["a", "b"]),
        )


def test_sharing_a_reservation_notifies_the_other_participants(team, trip) -> None:
    villa = services.save_child(
        team["owner"], trip, Reservation, {"title": "ویلا", "amount": 9_000}
    )
    services.share_reservation_cost(team["owner"], villa)
    dispatch_pending()
    assert Notification.objects.filter(user=team["member"].user, kind="reservation_shared").exists()
    assert not Notification.objects.filter(
        user=team["owner"].user, kind="reservation_shared"
    ).exists()
