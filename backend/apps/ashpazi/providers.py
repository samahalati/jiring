"""Where fresh prices come from: a Strategy + registry, like SMS and payment gateways.

There is no official price API in Iran, so the shipped provider reads a JSON feed
(`{"گوجه‌فرنگی": 450000, ...}` Rials per pack) from a URL or file the operator controls: a scraper,
a spreadsheet export or a partner's endpoint can sit behind it without touching this code.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol

import httpx
from django.conf import settings


class PriceProvider(Protocol):
    name: str

    def fetch(self) -> dict[str, int]: ...


class JsonFeedProvider:
    name = "feed"

    def __init__(self, location: str) -> None:
        self.location = location

    def fetch(self) -> dict[str, int]:
        if self.location.startswith(("http://", "https://")):
            resp = httpx.get(self.location, timeout=10, follow_redirects=False)
            resp.raise_for_status()
            raw = resp.json()
        else:
            raw = json.loads(Path(self.location).read_text(encoding="utf-8"))
        return {str(k): int(v) for k, v in raw.items() if isinstance(v, int | float) and v > 0}


def get_provider() -> PriceProvider | None:
    location = getattr(settings, "ASHPAZI_PRICE_FEED", "")
    return JsonFeedProvider(location) if location else None
