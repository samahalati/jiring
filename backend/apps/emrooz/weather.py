"""Weather + air quality behind a Strategy, cached and failure-tolerant.

`openmeteo` uses Open-Meteo's free, key-less forecast and air-quality endpoints. The field names
below follow their public docs; they have NOT been exercised live from this project's sandbox (the
hosts are not reachable there), so parsing is defensive and any failure is just "no weather".
"""

from __future__ import annotations

import logging
from dataclasses import asdict, dataclass
from typing import Any, Protocol

import httpx
from django.conf import settings
from django.core.cache import cache

log = logging.getLogger(__name__)
TTL = 30 * 60


@dataclass(frozen=True)
class Weather:
    temp: float
    low: float | None
    high: float | None
    code: int | None  # WMO weather code
    aqi: int | None  # US AQI


class WeatherProvider(Protocol):
    name: str

    def fetch(self, lat: float, lng: float) -> Weather | None: ...


def _num(v: Any) -> float | None:
    return float(v) if isinstance(v, int | float) and not isinstance(v, bool) else None


def parse_openmeteo(forecast: Any, air: Any) -> Weather | None:
    cur: Any = forecast.get("current") if isinstance(forecast, dict) else None
    temp = _num(cur.get("temperature_2m")) if isinstance(cur, dict) else None
    if temp is None:
        return None
    daily: Any = forecast.get("daily") if isinstance(forecast, dict) else None

    def first(key: str) -> float | None:
        vals = daily.get(key) if isinstance(daily, dict) else None
        return _num(vals[0]) if isinstance(vals, list) and vals else None

    acur = air.get("current") if isinstance(air, dict) else None
    aqi = _num(acur.get("us_aqi")) if isinstance(acur, dict) else None
    code = _num(cur.get("weather_code"))
    return Weather(
        temp=temp,
        low=first("temperature_2m_min"),
        high=first("temperature_2m_max"),
        code=int(code) if code is not None else None,
        aqi=int(aqi) if aqi is not None else None,
    )


class OpenMeteo:
    name = "openmeteo"

    def fetch(self, lat: float, lng: float) -> Weather | None:
        base: dict[str, Any] = {"latitude": lat, "longitude": lng, "timezone": "Asia/Tehran"}
        forecast = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                **base,
                "current": "temperature_2m,weather_code",
                "daily": "temperature_2m_max,temperature_2m_min",
                "forecast_days": 1,
            },
            timeout=5,
            follow_redirects=False,
        )
        forecast.raise_for_status()
        try:  # air quality is a bonus: its failure must not hide the temperature
            air = httpx.get(
                "https://air-quality-api.open-meteo.com/v1/air-quality",
                params={**base, "current": "us_aqi"},
                timeout=5,
                follow_redirects=False,
            )
            air.raise_for_status()
            air_json = air.json()
        except (httpx.HTTPError, ValueError):
            air_json = None
        return parse_openmeteo(forecast.json(), air_json)


class FakeWeather:
    name = "fake"

    def fetch(self, lat: float, lng: float) -> Weather | None:
        return Weather(temp=24.0, low=16.0, high=29.0, code=1, aqi=96)


def get_provider() -> WeatherProvider | None:
    backend = getattr(settings, "WEATHER_BACKEND", "none")
    if backend == "openmeteo":
        return OpenMeteo()
    return FakeWeather() if backend == "fake" else None


def current() -> dict[str, Any] | None:
    provider = get_provider()
    if provider is None:
        return None
    lat, lng = settings.EMROOZ_LAT, settings.EMROOZ_LNG
    key = f"emrooz:weather:{provider.name}:{lat:.2f}:{lng:.2f}"
    if (hit := cache.get(key)) is not None:
        return dict(hit)
    try:
        weather = provider.fetch(lat, lng)
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("weather fetch failed: %s", type(exc).__name__)
        return None
    if weather is None:
        return None
    data = asdict(weather)
    cache.set(key, data, TTL)
    return data
