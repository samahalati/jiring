from datetime import timedelta
from types import SimpleNamespace

import pytest
from django.urls import reverse
from django.utils import timezone
from pywebpush import WebPushException
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core.models import IdempotencyRecord
from apps.core.tasks import purge_idempotency
from apps.notifications import push, services
from apps.notifications.models import Notification, PushSubscription
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db
GOOD = "https://fcm.googleapis.com/fcm/send/abc123"
KEYS = {"p256dh": "BPubKey", "auth": "authsecret"}


@pytest.fixture(autouse=True)
def _clear_fake() -> None:
    push.FakeSender.sent.clear()


# --- SSRF: the server POSTs to a client-supplied URL -----------------------------------------------
@pytest.mark.parametrize(
    "url",
    [
        GOOD,
        "https://updates.push.services.mozilla.com/wpush/v2/xyz",
        "https://web.push.apple.com/QWERTY",
        "https://wns2-par02p.notify.windows.com/w/?token=x",
        "https://FCM.googleapis.com:443/fcm/send/x",
    ],
)
def test_known_push_services_are_allowed(url: str) -> None:
    assert push.is_allowed_endpoint(url)


@pytest.mark.parametrize(
    "url",
    [
        "http://fcm.googleapis.com/fcm/send/x",  # not https
        "https://127.0.0.1/x",
        "https://169.254.169.254/latest/meta-data/",
        "https://localhost:8000/api/",
        "https://evil.example.com/fcm.googleapis.com",
        "https://fcm.googleapis.com.evil.com/x",  # suffix trick
        "https://evilfcm.googleapis.com.attacker.io/x",
        "https://fcm.googleapis.com@evil.com/x",  # userinfo trick: real host is evil.com
        "https://user:pw@fcm.googleapis.com/x",
        "https://fcm.googleapis.com:8443/x",  # odd port
        "ftp://fcm.googleapis.com/x",
        "not a url",
        "",
    ],
)
def test_everything_else_is_refused(url: str) -> None:
    assert not push.is_allowed_endpoint(url)


# --- API -------------------------------------------------------------------------------------------
def body(endpoint: str = GOOD) -> dict:
    return {"endpoint": endpoint, "keys": KEYS}


def test_subscribe_validate_and_unsubscribe(api, user) -> None:
    url = reverse("push-subscription")
    assert api.post(url, body(), format="json").status_code == 204
    assert PushSubscription.objects.get().user == user
    assert api.post(url, body("https://internal.corp/hook"), format="json").status_code == 422
    assert api.post(url, {"endpoint": GOOD}, format="json").status_code == 400  # keys missing
    assert api.delete(url, {"endpoint": GOOD}, format="json").status_code == 204
    assert not PushSubscription.objects.exists()


def test_device_changing_hands_stops_notifying_the_previous_user(api) -> None:
    other = APIClient()
    other.force_authenticate(UserFactory())
    api.post(reverse("push-subscription"), body(), format="json")
    other.post(reverse("push-subscription"), body(), format="json")  # same browser, new login
    assert PushSubscription.objects.count() == 1
    assert PushSubscription.objects.get().user != api.handler._force_user


def test_cannot_unsubscribe_someone_elses_device(api) -> None:
    other = APIClient()
    other.force_authenticate(UserFactory())
    other.post(reverse("push-subscription"), body(), format="json")
    api.delete(reverse("push-subscription"), {"endpoint": GOOD}, format="json")
    assert PushSubscription.objects.count() == 1


def test_device_cap_keeps_the_newest(user) -> None:
    for i in range(services.MAX_DEVICES + 3):
        services.subscribe_push(user, endpoint=f"{GOOD}{i}", p256dh="k", auth="a")
    assert PushSubscription.objects.filter(user=user).count() == services.MAX_DEVICES


def test_config_exposes_only_the_public_key(api) -> None:
    r = api.get(reverse("push-config")).json()
    assert r == {"enabled": True, "public_key": "BTestPublicKey"}
    assert APIClient().get(reverse("push-config")).status_code in (401, 403)


# --- relay -----------------------------------------------------------------------------------------
@pytest.fixture
def pair(user):
    circle = circles.create_circle(owner=user, name="خانه")
    ali = Membership.objects.get(circle=circle, user=user)
    sara = Membership.objects.create(circle=circle, user=UserFactory())
    return ali, sara


def notify(sara, *, event="e1", title="هزینه‌ی جدید") -> None:
    services.notify_members(
        [str(sara.pk)], event_id=event, kind="expense_added", title=title,
        data={"circle_id": str(sara.circle_id)},
    )  # fmt: skip


def test_push_goes_out_once_to_every_device_with_a_deep_link(pair) -> None:
    ali, sara = pair
    services.subscribe_push(sara.user, endpoint=GOOD + "1", p256dh="k", auth="a")
    services.subscribe_push(sara.user, endpoint=GOOD + "2", p256dh="k", auth="a")
    notify(sara)
    assert services.push_pending() == 2
    assert {e for e, _ in push.FakeSender.sent} == {GOOD + "1", GOOD + "2"}
    payload = push.FakeSender.sent[0][1]
    assert payload["title"] == "هزینه‌ی جدید" and payload["url"] == f"/circles/{sara.circle_id}"
    assert services.push_pending() == 0  # claimed: a second run is a no-op


def test_redelivered_event_does_not_push_again(pair) -> None:
    _, sara = pair
    services.subscribe_push(sara.user, endpoint=GOOD, p256dh="k", auth="a")
    notify(sara)
    services.push_pending()
    notify(sara)  # the outbox may deliver the same event twice: dedupe_key swallows it
    assert services.push_pending() == 0 and len(push.FakeSender.sent) == 1


def test_dead_subscription_is_pruned_and_others_still_get_it(pair) -> None:
    _, sara = pair
    services.subscribe_push(
        sara.user, endpoint="https://fcm.googleapis.com/gone", p256dh="k", auth="a"
    )
    services.subscribe_push(sara.user, endpoint=GOOD, p256dh="k", auth="a")
    notify(sara)
    assert services.push_pending() == 1
    assert list(PushSubscription.objects.values_list("endpoint", flat=True)) == [GOOD]


def test_stale_notifications_are_in_app_only(pair) -> None:
    _, sara = pair
    services.subscribe_push(sara.user, endpoint=GOOD, p256dh="k", auth="a")
    notify(sara)
    Notification.objects.update(
        created_at=timezone.now() - services.PUSH_WINDOW - timedelta(minutes=1)
    )
    assert services.push_pending() == 0 and not push.FakeSender.sent


def test_no_sender_means_nothing_is_claimed(pair, settings) -> None:
    _, sara = pair
    notify(sara)
    settings.PUSH_BACKEND = "none"
    assert services.push_pending() == 0
    assert Notification.objects.get().pushed_at is None  # enabling push later doesn't blast history


def test_user_without_devices_is_simply_skipped(pair) -> None:
    _, sara = pair
    notify(sara)
    assert services.push_pending() == 0
    assert Notification.objects.get().pushed_at is not None


# --- the real sender, with the network mocked ----------------------------------------------------
def sub(endpoint: str = GOOD) -> PushSubscription:
    return PushSubscription(endpoint=endpoint, p256dh="k", auth="a")


def test_webpush_sender_maps_outcomes(monkeypatch) -> None:
    sender = push.WebPushSender("priv", "mailto:a@b.c")
    calls = []
    monkeypatch.setattr(push, "webpush", lambda **kw: calls.append(kw))
    assert sender.send(sub(), {"t": 1}) == "ok"
    assert calls[0]["vapid_claims"] == {"sub": "mailto:a@b.c"}
    assert calls[0]["requests_session"].max_redirects == 0  # never follow a redirect off-list

    def gone(**kw):
        raise WebPushException("x", response=SimpleNamespace(status_code=410))

    monkeypatch.setattr(push, "webpush", gone)
    assert sender.send(sub(), {}) == "gone"

    def boom(**kw):
        raise WebPushException("x", response=SimpleNamespace(status_code=500))

    monkeypatch.setattr(push, "webpush", boom)
    assert sender.send(sub(), {}) == "error"


def test_webpush_sender_never_calls_an_unlisted_host(monkeypatch) -> None:
    called = []
    monkeypatch.setattr(push, "webpush", lambda **kw: called.append(kw))
    assert (
        push.WebPushSender("k", "mailto:a@b.c").send(sub("http://169.254.169.254/x"), {}) == "gone"
    )
    assert not called


# --- idempotency housekeeping ----------------------------------------------------------------------
def test_old_idempotency_records_are_purged() -> None:
    old = IdempotencyRecord.objects.create(key="old", scope="s", status=201, body={})
    IdempotencyRecord.objects.create(key="new", scope="s", status=201, body={})
    IdempotencyRecord.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timedelta(days=31)
    )
    assert purge_idempotency() == 1
    assert IdempotencyRecord.objects.get().key == "new"
