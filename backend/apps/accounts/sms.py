"""SMS gateway adapters (Strategy + Adapter): the domain only knows `SmsSender`.

Swap providers with the SMS_BACKEND setting; tests use the in-memory one.
"""

from __future__ import annotations

import logging
from typing import ClassVar, Protocol

import httpx
from django.conf import settings

log = logging.getLogger(__name__)


class SmsSender(Protocol):
    def send_otp(self, phone: str, code: str) -> None: ...


class ConsoleSmsSender:
    """Development: print the code instead of sending it."""

    def send_otp(self, phone: str, code: str) -> None:
        log.warning("OTP for %s is %s", phone, code)


class MemorySmsSender:
    """Tests: collect messages so assertions can read the code."""

    outbox: ClassVar[list[tuple[str, str]]] = []

    def send_otp(self, phone: str, code: str) -> None:
        self.outbox.append((phone, code))


class KavenegarSmsSender:
    """Kavenegar verify-lookup API (template based, the right route for OTP)."""

    base_url = "https://api.kavenegar.com/v1"

    def __init__(self, api_key: str, template: str, client: httpx.Client | None = None) -> None:
        self._url = f"{self.base_url}/{api_key}/verify/lookup.json"
        self._template = template
        self._client = client or httpx.Client(timeout=5.0)

    def send_otp(self, phone: str, code: str) -> None:
        receptor = "0" + phone.removeprefix("+98")
        response = self._client.get(
            self._url, params={"receptor": receptor, "token": code, "template": self._template}
        )
        response.raise_for_status()


def get_sms_sender() -> SmsSender:
    backend = settings.SMS_BACKEND
    if backend == "kavenegar":
        return KavenegarSmsSender(settings.KAVENEGAR_API_KEY, settings.KAVENEGAR_OTP_TEMPLATE)
    if backend == "memory":
        return MemorySmsSender()
    return ConsoleSmsSender()
