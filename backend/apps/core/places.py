"""Place search behind a Strategy + registry, like SMS and payments.

`neshan` calls Neshan's search API (https://api.neshan.org/v1/search, key in the `Api-Key` header).
The request/response shape below follows Neshan's public docs as I know them; it has NOT been
exercised against the live service from this project's CI/sandbox (the host is not reachable
there), so the parser is defensive and every failure degrades to "no suggestions", never a 500.
With no key configured the feature is simply off and the UI falls back to a free-text place.
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any, Protocol

import httpx
from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)
MAX_RESULTS = 8


@dataclass(frozen=True)
class Place:
    title: str
    address: str
    lat: float
    lng: float


class PlaceSearch(Protocol):
    name: str

    def search(self, term: str, near: tuple[float, float] | None) -> list[Place]: ...


def _valid(lat: Any, lng: Any) -> bool:
    return (
        isinstance(lat, int | float)
        and isinstance(lng, int | float)
        and -90 <= lat <= 90
        and -180 <= lng <= 180
    )


class NeshanPlaces:
    name = "neshan"
    url = "https://api.neshan.org/v1/search"
    # Tehran: Neshan wants a bias point; without one we centre on the capital
    default_near = (35.6892, 51.3890)

    def __init__(self, api_key: str) -> None:
        self.api_key = api_key

    def search(self, term: str, near: tuple[float, float] | None) -> list[Place]:
        lat, lng = near or self.default_near
        resp = httpx.get(
            self.url,
            params={"term": term, "lat": lat, "lng": lng},
            headers={"Api-Key": self.api_key},
            timeout=5,
            follow_redirects=False,
        )
        resp.raise_for_status()
        return parse_neshan(resp.json())


def parse_neshan(payload: Any) -> list[Place]:
    """`{"items": [{"title", "address", "location": {"x": lng, "y": lat}}]}` -> places.

    Anything malformed is skipped rather than raised."""
    out: list[Place] = []
    items = payload.get("items") if isinstance(payload, dict) else None
    for it in items if isinstance(items, list) else []:
        loc = it.get("location") if isinstance(it, dict) else None
        if not isinstance(loc, dict) or not _valid(loc.get("y"), loc.get("x")):
            continue
        title = str(it.get("title") or "").strip()[:120]
        if title:
            out.append(
                Place(title, str(it.get("address") or "")[:200], float(loc["y"]), float(loc["x"]))
            )
    return out[:MAX_RESULTS]


class FakePlaces:
    """Deterministic offline provider for dev, tests and demos."""

    name = "fake"
    _known = (
        Place("برج میلاد", "تهران، بزرگراه همت", 35.7448, 51.3753),
        Place("میدان نقش جهان", "اصفهان", 32.6572, 51.6776),
        Place("تخت جمشید", "فارس، مرودشت", 29.9355, 52.8916),
        Place("ساحل بابلسر", "مازندران، بابلسر", 36.7025, 52.6557),
    )

    def search(self, term: str, near: tuple[float, float] | None) -> list[Place]:
        return [p for p in self._known if term in p.title or term in p.address]


def get_provider() -> PlaceSearch | None:
    backend = getattr(settings, "PLACES_BACKEND", "none")
    if backend == "fake":
        return FakePlaces()
    key = getattr(settings, "NESHAN_API_KEY", "")
    return NeshanPlaces(key) if backend == "neshan" and key else None


def search(term: str, near: tuple[float, float] | None = None) -> list[dict[str, Any]]:
    """Cached (a day: places don't move), failure-tolerant. Returns [] when off or on any error."""
    provider, term = get_provider(), term.strip()[:80]
    if provider is None or len(term) < 2:
        return []
    bias = f"{round(near[0], 1)},{round(near[1], 1)}" if near else ""
    key = f"places:{provider.name}:{term}:{bias}"
    if (hit := cache.get(key)) is not None:
        return list(hit)
    try:
        found = [asdict(p) for p in provider.search(term, near)]
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("place search failed: %s", type(exc).__name__)
        return []  # not cached: the next keystroke may succeed
    cache.set(key, found, 24 * 3600)
    return found


def enabled() -> bool:
    return get_provider() is not None
