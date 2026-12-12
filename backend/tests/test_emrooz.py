import datetime as dt

import httpx
import pytest
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from apps.ashpazi import services as ashpazi
from apps.ashpazi.models import Ingredient, Recipe
from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.money import Money
from apps.emrooz import calendar, selectors, weather
from apps.ledger import recurring
from apps.ledger import services as ledger
from apps.ledger.models import Settlement
from apps.safar.models import ItineraryItem, Trip
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


# --- pure calendar ---------------------------------------------------------------------------
def test_nowruz_1404_is_a_friday_holiday() -> None:
    d = calendar.describe(dt.date(2025, 3, 21))  # 1 Farvardin 1404
    assert (d.year, d.month, d.day) == (1404, 1, 1)
    assert d.weekday == "جمعه" and d.is_friday and d.is_holiday
    assert d.occasions == ("نوروز",) and d.month_name == "فروردین"


def test_weekday_names_follow_the_persian_week() -> None:
    assert calendar.describe(dt.date(2025, 3, 22)).weekday == "شنبه"  # Saturday starts the week
    assert calendar.describe(dt.date(2025, 3, 26)).weekday == "چهارشنبه"


def test_yalda_is_an_occasion_but_not_a_day_off() -> None:
    d = calendar.describe(dt.date(2025, 12, 21))  # 30 Azar 1404
    assert (d.month, d.day) == (9, 30)
    assert d.occasions == ("شب یلدا",) and not d.is_holiday


def test_ordinary_day_has_nothing() -> None:
    d = calendar.describe(dt.date(2025, 5, 7))  # Wednesday
    assert d.occasions == () and not d.is_holiday


# --- weather ---------------------------------------------------------------------------------
def test_parse_openmeteo_and_junk() -> None:
    forecast = {
        "current": {"temperature_2m": 31.5, "weather_code": 3},
        "daily": {"temperature_2m_max": [35.0], "temperature_2m_min": [22.0]},
    }
    w = weather.parse_openmeteo(forecast, {"current": {"us_aqi": 112}})
    assert w == weather.Weather(31.5, 22.0, 35.0, 3, 112)
    assert weather.parse_openmeteo(forecast, None).aqi is None  # air quality is optional
    for junk in (None, "x", {}, {"current": {}}, {"current": {"temperature_2m": "hot"}}, []):
        assert weather.parse_openmeteo(junk, None) is None


@override_settings(WEATHER_BACKEND="openmeteo")
def test_outage_is_no_weather_not_an_error(monkeypatch, api) -> None:
    def boom(*a, **k):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "get", boom)
    r = api.get(reverse("weather"))
    assert r.status_code == 200 and r.json() == {"enabled": True, "weather": None}


@override_settings(WEATHER_BACKEND="none")
def test_weather_off_by_default(api) -> None:
    assert api.get(reverse("weather")).json() == {"enabled": False, "weather": None}


def test_weather_is_cached(api, monkeypatch) -> None:
    calls = []
    real = weather.FakeWeather.fetch
    monkeypatch.setattr(
        weather.FakeWeather, "fetch", lambda self, a, b: calls.append(1) or real(self, a, b)
    )
    api.get(reverse("weather"))
    body = api.get(reverse("weather")).json()
    assert len(calls) == 1 and body["weather"]["aqi"] == 96


# --- digest ----------------------------------------------------------------------------------
@pytest.fixture
def home(user):
    circle = circles.create_circle(owner=user, name="خانه")
    ali = Membership.objects.get(circle=circle, user=user)
    sara = Membership.objects.create(circle=circle, user=UserFactory())
    return ali, sara


def test_digest_gathers_every_module(home) -> None:
    ali, sara = home
    today = dt.date(2025, 5, 7)

    ledger.add_expense(
        sara,
        description="شام",
        amount=Money(300_000),
        split_input={"members": [str(ali.pk), str(sara.pk)]},
    )
    Settlement.objects.create(circle=ali.circle, sender=sara, receiver=ali, amount=1000)
    ledger.set_budget(ali, category="food", limit=Money(1_000_000))  # shown only once at >= 80 %
    ledger.set_budget(ali, category="fun", limit=Money(1_000_000))
    ledger.add_expense(
        ali, description="رستوران", amount=Money(900_000), category="food", spent_on=today,
        split_input={"members": [str(ali.pk)]},
    )  # fmt: skip
    recurring.create(ali, description="اجاره", amount=Money(5_000_000), first_due=today + dt.timedelta(days=3),
                     unit="month", split_input={"members": [str(ali.pk), str(sara.pk)]})  # fmt: skip

    recipe = Recipe.objects.create(circle=ali.circle, title="کوکو")
    ashpazi.plan_meal(ali, day=today, meal="dinner", recipe=recipe, servings=4)
    egg = Ingredient.objects.create(name="تخم‌مرغ")
    milk = Ingredient.objects.create(name="شیر")
    ashpazi.set_pantry_item(ali, ingredient=egg, qty=6, expires_on=today + dt.timedelta(days=1))
    ashpazi.set_pantry_item(
        sara, ingredient=milk, qty=1000, expires_on=today + dt.timedelta(days=1), shared=False
    )

    trip = Trip.objects.create(
        circle=ali.circle,
        title="شمال",
        start_date=today,
        end_date=today + dt.timedelta(days=2),
        created_by=ali,
    )
    ItineraryItem.objects.create(trip=trip, day=today, title="صبحانه", place="ساحل")

    d = selectors.today_digest(ali, today)
    assert d["money"]["balance"] == -150_000  # sara paid 300k for two: ali owes half
    assert d["money"]["to_confirm"] == 1
    assert [(b["category"], b["state"]) for b in d["money"]["budgets"]] == [("food", "warn")]
    assert [r["description"] for r in d["money"]["recurring_due"]] == ["اجاره"]
    assert d["cook"]["meals"] == [{"meal": "dinner", "title": "کوکو", "servings": 4}]
    assert [e["name"] for e in d["cook"]["expiring"]] == [
        "تخم‌مرغ"
    ]  # sara's private milk stays hidden
    assert d["trip"]["kind"] == "active" and d["trip"]["day_number"] == 1
    assert d["trip"]["items"][0]["title"] == "صبحانه"


def test_dinner_suggestion_is_the_best_pantry_match_and_vanishes_once_planned(home) -> None:
    ali, sara = home
    today = dt.date(2025, 5, 7)
    egg, rice, saffron = (Ingredient.objects.create(name=n) for n in ("تخم‌مرغ", "برنج", "زعفران"))
    omelet = ashpazi.save_recipe(
        ali, title="املت", base_servings=4, lines=[{"ingredient": egg.pk, "qty": 4}]
    )
    ashpazi.save_recipe(
        ali,
        title="پلو",
        base_servings=4,
        lines=[{"ingredient": rice.pk, "qty": 500}, {"ingredient": saffron.pk, "qty": 2}],
    )
    ashpazi.set_pantry_item(ali, ingredient=egg, qty=6)
    ashpazi.set_pantry_item(sara, ingredient=rice, qty=900, shared=False)  # private: not counted

    s = selectors.today_digest(ali, today)["cook"]["suggestion"]
    assert s["title"] == "املت" and s["missing"] == [] and s["recipe"] == omelet.pk

    ashpazi.plan_meal(ali, day=today, meal="dinner", recipe=omelet, servings=4)
    assert selectors.today_digest(ali, today)["cook"]["suggestion"] is None


def test_no_suggestion_for_an_empty_kitchen(home) -> None:
    ali, _ = home
    assert selectors.today_digest(ali, dt.date(2025, 5, 7))["cook"]["suggestion"] is None


def test_upcoming_trip_and_empty_circle(home) -> None:
    ali, _ = home
    today = dt.date(2025, 5, 7)
    d = selectors.today_digest(ali, today)
    assert (
        d["trip"] is None
        and d["cook"] == {"suggestion": None, "meals": [], "expiring": []}
        and d["money"]["balance"] == 0
    )
    Trip.objects.create(
        circle=ali.circle,
        title="کویر",
        start_date=today + dt.timedelta(days=10),
        end_date=today + dt.timedelta(days=12),
        created_by=ali,
    )
    assert selectors.today_digest(ali, today)["trip"]["days_to_go"] == 10
    Trip.objects.create(
        circle=ali.circle,
        title="دور",
        start_date=today + dt.timedelta(days=400),
        end_date=today + dt.timedelta(days=401),
        created_by=ali,
    )
    assert selectors.today_digest(ali, today)["trip"]["title"] == "کویر"


def test_api_requires_membership(api, home) -> None:
    ali, _ = home
    url = reverse("today", args=[ali.circle_id])
    r = api.get(url)
    assert r.status_code == 200
    body = r.json()
    assert body["jalali"]["month_name"] and body["calendar_note"] and "money" in body
    stranger = APIClient()
    stranger.force_authenticate(UserFactory())
    assert stranger.get(url).status_code == 404
    assert APIClient().get(url).status_code in (401, 403)


# --- prayer times and lunar occasions (pure) --------------------------------------------------
def test_prayer_times_are_ordered_and_match_tehran_in_midwinter() -> None:
    from apps.emrooz import prayer

    t = prayer.times_for(dt.date(2025, 12, 21), 35.6892, 51.3890)
    order = [t.fajr, t.sunrise, t.dhuhr, t.sunset, t.maghrib]
    assert order == sorted(order)  # HH:MM strings sort chronologically within a day

    def minutes(s: str) -> int:
        return int(s[:2]) * 60 + int(s[3:])

    # published Tehran values for the winter solstice are within a few minutes of these
    assert abs(minutes(t.sunrise) - minutes("07:10")) <= 3
    assert abs(minutes(t.sunset) - minutes("16:55")) <= 3
    assert abs(minutes(t.maghrib) - minutes("17:15")) <= 4
    assert minutes(t.midnight) in range(minutes("23:00"), minutes("23:45"))


def test_prayer_days_get_longer_in_summer() -> None:
    from apps.emrooz import prayer

    def span(d: dt.date) -> int:
        t = prayer.times_for(d, 35.6892, 51.3890)
        return (
            int(t.sunset[:2]) * 60
            + int(t.sunset[3:])
            - int(t.sunrise[:2]) * 60
            - int(t.sunrise[3:])
        )

    assert span(dt.date(2025, 6, 21)) > span(dt.date(2025, 3, 21)) > span(dt.date(2025, 12, 21))


def test_hijri_dates_and_occasions_are_close_to_the_announced_ones() -> None:
    from apps.emrooz import hijri

    assert hijri.to_hijri(dt.date(2025, 3, 1)) == (1446, 9, 1)  # Iran announced 2 March: +/-1 day
    assert hijri.occasion_on(dt.date(2025, 7, 6)) == ("عاشورای حسینی", True)
    assert hijri.occasion_on(dt.date(2025, 7, 5)) == ("تاسوعای حسینی", True)
    assert hijri.occasion_on(dt.date(2025, 7, 7)) is None


def test_lunar_occasions_never_flip_the_official_day_off(home) -> None:
    ali, _ = home
    ashura = dt.date(2025, 7, 6)  # a Sunday
    d = selectors.today_digest(ali, ashura)
    assert d["lunar"] == [{"name": "عاشورای حسینی", "likely_holiday": True}]
    assert d["is_holiday"] is False  # only the official solar table may set it
    assert set(d["prayer"]) >= {"fajr", "maghrib", "method"}
