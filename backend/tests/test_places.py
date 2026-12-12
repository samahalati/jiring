import httpx
import pytest
from django.test import override_settings
from django.urls import reverse

from apps.core import places

pytestmark = pytest.mark.django_db


def test_parse_neshan_is_defensive() -> None:
    good = {
        "items": [{"title": "برج میلاد", "address": "تهران", "location": {"x": 51.37, "y": 35.74}}]
    }
    assert places.parse_neshan(good) == [places.Place("برج میلاد", "تهران", 35.74, 51.37)]
    junk = [
        None, "x", {}, {"items": "no"},
        {"items": [None, 3, {"title": "a"}, {"title": "b", "location": {"x": "1", "y": 2}},
                   {"title": "c", "location": {"x": 999, "y": 35}}, {"title": " ", "location": {"x": 1, "y": 2}}]},
    ]  # fmt: skip
    assert all(places.parse_neshan(j) == [] for j in junk)


@override_settings(PLACES_BACKEND="none")
def test_disabled_without_key_or_backend() -> None:
    assert places.get_provider() is None and not places.enabled()
    assert places.search("تهران") == []


@override_settings(PLACES_BACKEND="neshan", NESHAN_API_KEY="")
def test_neshan_needs_a_key() -> None:
    assert places.get_provider() is None


@override_settings(PLACES_BACKEND="neshan", NESHAN_API_KEY="service.test")
def test_neshan_request_shape_failures_and_cache(monkeypatch) -> None:
    calls: list[dict] = []

    def fake_get(url, params, headers, timeout, follow_redirects):
        calls.append({"url": url, "params": params, "headers": headers})
        return httpx.Response(
            200, json={"items": [{"title": "کافه", "address": "x", "location": {"x": 51.4, "y": 35.7}}]},
            request=httpx.Request("GET", url),
        )  # fmt: skip

    monkeypatch.setattr(httpx, "get", fake_get)
    assert places.search("کافه")[0]["title"] == "کافه"
    assert places.search("کافه")  # second call is served from cache
    assert len(calls) == 1
    assert (
        calls[0]["headers"] == {"Api-Key": "service.test"} and calls[0]["params"]["term"] == "کافه"
    )

    def boom(*a, **k):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(httpx, "get", boom)
    assert places.search("پارک") == []  # an outage is "no suggestions", not a 500


def test_api_search(api) -> None:
    url = reverse("place-search")
    r = api.get(url, {"q": "اصفهان"})
    assert r.status_code == 200 and r.json()["enabled"] is True
    assert r.json()["results"][0]["title"] == "میدان نقش جهان"
    assert api.get(url, {"q": "x"}).json()["results"] == []  # too short
    assert api.get(url, {"q": "برج", "lat": "abc", "lng": "1"}).status_code == 200
    from rest_framework.test import APIClient

    assert APIClient().get(url, {"q": "برج"}).status_code in (401, 403)
