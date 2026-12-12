"""Web Push delivery behind a Strategy, like SMS and payments.

The server POSTs to a URL the *client* supplies (the push-service endpoint). Left unchecked that is
an SSRF primitive, so endpoints must be https on the standard port and on a known push service host.
"""

from __future__ import annotations

import json
import logging
from typing import Any, ClassVar, Literal, Protocol
from urllib.parse import urlsplit

import requests
from django.conf import settings
from pywebpush import WebPushException, webpush

from .models import Notification, PushSubscription

log = logging.getLogger(__name__)
Outcome = Literal["ok", "gone", "error"]

# Chrome/Edge/Opera/Brave -> FCM, Firefox -> Mozilla autopush, Safari -> Apple, Edge legacy -> WNS
PUSH_SERVICES = (
    "fcm.googleapis.com",
    "push.services.mozilla.com",
    "push.apple.com",
    "notify.windows.com",
)


def is_allowed_endpoint(url: str) -> bool:
    try:
        parts = urlsplit(url)
        host, port = (parts.hostname or "").lower(), parts.port
    except ValueError:
        return False
    if parts.scheme != "https" or parts.username or parts.password or port not in (None, 443):
        return False
    return any(host == d or host.endswith("." + d) for d in PUSH_SERVICES)


def target_url(data: dict[str, Any]) -> str:
    """Where tapping the notification leads (ids in, same-origin path out)."""
    circle, trip = data.get("circle_id"), data.get("trip_id")
    if not circle:
        return "/"
    return f"/circles/{circle}/trips/{trip}" if trip else f"/circles/{circle}"


def payload_for(n: Notification) -> dict[str, Any]:
    return {"title": n.title, "body": n.body, "url": target_url(n.data), "tag": n.kind}


class PushSender(Protocol):
    name: str

    def send(self, sub: PushSubscription, payload: dict[str, Any]) -> Outcome: ...


class WebPushSender:
    name = "webpush"

    def __init__(self, private_key: str, subject: str) -> None:
        self.private_key, self.subject = private_key, subject

    def send(self, sub: PushSubscription, payload: dict[str, Any]) -> Outcome:
        if not is_allowed_endpoint(sub.endpoint):
            return "gone"  # stored before the allowlist existed, or tampered with: drop it
        session = requests.Session()
        session.max_redirects = 0  # a push service never redirects; never follow one off-list
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                },
                data=json.dumps(payload),
                vapid_private_key=self.private_key,
                vapid_claims={"sub": self.subject},
                requests_session=session,
                timeout=5,
                ttl=3600,
            )
        except WebPushException as exc:
            code = exc.response.status_code if exc.response is not None else None
            return "gone" if code in (404, 410) else "error"
        except (requests.RequestException, ValueError) as exc:
            log.warning("push failed: %s", type(exc).__name__)
            return "error"
        return "ok"


class FakeSender:
    """Records what would be sent; endpoints containing `gone` simulate an expired subscription."""

    name = "fake"
    sent: ClassVar[list[tuple[str, dict[str, Any]]]] = []

    def send(self, sub: PushSubscription, payload: dict[str, Any]) -> Outcome:
        if "gone" in sub.endpoint:
            return "gone"
        self.sent.append((sub.endpoint, payload))
        return "ok"


def get_sender() -> PushSender | None:
    backend = getattr(settings, "PUSH_BACKEND", "none")
    if backend == "fake":
        return FakeSender()
    key = getattr(settings, "VAPID_PRIVATE_KEY", "")
    if backend == "webpush" and key:
        return WebPushSender(key, settings.VAPID_SUBJECT)
    return None


def public_key() -> str:
    return str(getattr(settings, "VAPID_PUBLIC_KEY", ""))
