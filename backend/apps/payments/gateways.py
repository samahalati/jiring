"""Payment gateway adapters. The domain depends on the `PaymentGateway` protocol only (DIP);
Zarinpal, the offline fake, or any future gateway plug in through `PAYMENT_GATEWAY`."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Protocol

import httpx
from django.conf import settings

from apps.core.exceptions import DomainError
from apps.core.money import Money


class PaymentFailed(DomainError):
    code, http_status = "payment_failed", 402


@dataclass(frozen=True)
class Started:
    authority: str
    redirect_url: str


class PaymentGateway(Protocol):
    name: str

    def start(self, *, amount: Money, description: str, callback_url: str) -> Started: ...
    def verify(self, *, authority: str, amount: Money) -> str:
        """Return the bank reference id, or raise `PaymentFailed`."""
        ...


class FakeGateway:
    """Local/demo gateway: the 'bank page' is the callback itself with Status=OK."""

    name = "fake"

    def start(self, *, amount: Money, description: str, callback_url: str) -> Started:
        authority = f"FAKE-{uuid.uuid4().hex[:16]}"
        return Started(authority, f"{callback_url}?Authority={authority}&Status=OK")

    def verify(self, *, authority: str, amount: Money) -> str:
        return f"REF-{authority[-8:]}"


class ZarinpalGateway:
    """Zarinpal v4 REST API. Amounts are sent in Rials (`currency=IRR`), matching `Money`."""

    name = "zarinpal"

    def __init__(
        self, merchant_id: str, *, sandbox: bool, client: httpx.Client | None = None
    ) -> None:
        host = "sandbox.zarinpal.com" if sandbox else "payment.zarinpal.com"
        self._api, self._pay = f"https://{host}/pg/v4/payment", f"https://{host}/pg/StartPay"
        self._merchant, self._client = merchant_id, client or httpx.Client(timeout=10.0)

    def _call(self, path: str, body: dict[str, object]) -> dict[str, object]:
        res = self._client.post(
            f"{self._api}/{path}.json", json={"merchant_id": self._merchant, **body}
        )
        data = res.json().get("data")
        if not isinstance(data, dict) or not data:
            raise PaymentFailed("پاسخ درگاه نامعتبر است")
        return data

    def start(self, *, amount: Money, description: str, callback_url: str) -> Started:
        body = {"amount": amount.rials, "currency": "IRR"}
        data = self._call(
            "request", {**body, "description": description, "callback_url": callback_url}
        )
        if data.get("code") != 100 or not data.get("authority"):
            raise PaymentFailed("شروع پرداخت ناموفق بود")
        authority = str(data["authority"])
        return Started(authority, f"{self._pay}/{authority}")

    def verify(self, *, authority: str, amount: Money) -> str:
        data = self._call("verify", {"amount": amount.rials, "authority": authority})
        if data.get("code") not in (100, 101):  # 101 = already verified
            raise PaymentFailed("تأیید پرداخت ناموفق بود")
        return str(data["ref_id"])


def get_gateway() -> PaymentGateway:
    if settings.PAYMENT_GATEWAY == "zarinpal":
        return ZarinpalGateway(settings.ZARINPAL_MERCHANT_ID, sandbox=settings.ZARINPAL_SANDBOX)
    return FakeGateway()
