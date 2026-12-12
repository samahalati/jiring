import httpx
import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.circles import services as circles
from apps.circles.models import Membership
from apps.core import events
from apps.core.exceptions import PermissionDenied
from apps.core.money import Money
from apps.ledger import services as ledger
from apps.ledger.models import Settlement
from apps.notifications.models import Notification
from apps.payments import services as payments
from apps.payments.gateways import FakeGateway, PaymentFailed, ZarinpalGateway
from apps.payments.models import Payment
from tests.factories import UserFactory

pytestmark = pytest.mark.django_db


@pytest.fixture
def duo(user):
    circle = circles.create_circle(owner=user, name="x")
    ali = Membership.objects.get(circle=circle, user=user)
    sara = Membership.objects.create(circle=circle, user=UserFactory())
    return ali, sara


def _expense(ali, sara, amount=1000):
    return ledger.add_expense(ali, description="شام", amount=Money(amount), split_kind="equal",
                              split_input={"members": [str(ali.pk), str(sara.pk)]})  # fmt: skip


def test_expense_event_notifies_the_other_participant_exactly_once(duo) -> None:
    ali, sara = duo
    _expense(ali, sara)
    events.dispatch_pending()
    events.dispatch_pending()  # a re-run must not duplicate
    mine = Notification.objects.filter(kind="expense_added")
    assert [n.user_id for n in mine] == [sara.user_id]  # the actor is not notified of own action
    assert "شام" in mine[0].title


def test_settlement_lifecycle_notifications(duo) -> None:
    ali, sara = duo
    s = ledger.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(100))
    ledger.confirm_settlement(ali, s)
    events.dispatch_pending()
    assert Notification.objects.filter(user=ali.user, kind="settlement_pending").exists()
    assert Notification.objects.filter(user=sara.user, kind="settlement_confirmed").exists()


def test_notification_api(api: APIClient, duo) -> None:
    ali, sara = duo
    _expense(sara, ali)  # sara pays, so ali (the API user) is notified
    events.dispatch_pending()
    assert api.get(reverse("notification-unread")).data == {"count": 1}
    listed = api.get(reverse("notification-list"), {"unread": "true"})
    assert listed.data["count"] == 1
    assert api.post(reverse("notification-read"), {}, format="json").data == {"updated": 1}
    assert api.get(reverse("notification-unread")).data == {"count": 0}


# --- payments ---------------------------------------------------------------------------------
def test_online_payment_confirms_the_settlement_once(duo) -> None:
    ali, sara = duo
    s = ledger.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(500))
    url = payments.start_payment(sara, s, callback_url="http://t/cb", gateway=FakeGateway())
    authority = url.split("Authority=")[1].split("&")[0]
    paid = payments.complete_payment(authority, ok=True, gateway=FakeGateway())
    again = payments.complete_payment(
        authority, ok=True, gateway=FakeGateway()
    )  # replayed callback
    s.refresh_from_db()
    assert paid.status == again.status == Payment.Status.PAID
    assert s.status == Settlement.Status.CONFIRMED and s.method == Settlement.Method.GATEWAY


def test_cancelled_payment_leaves_the_settlement_pending(duo) -> None:
    ali, sara = duo
    s = ledger.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(500))
    url = payments.start_payment(sara, s, callback_url="http://t/cb", gateway=FakeGateway())
    payment = payments.complete_payment(url.split("Authority=")[1].split("&")[0], ok=False)
    s.refresh_from_db()
    assert payment.status == Payment.Status.FAILED and s.status == Settlement.Status.PENDING


def test_only_the_sender_can_pay_online(duo) -> None:
    ali, sara = duo
    s = ledger.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(500))
    with pytest.raises(PermissionDenied):
        payments.start_payment(ali, s, callback_url="x", gateway=FakeGateway())


def test_payment_http_flow_redirects_back_to_the_app(duo, anon: APIClient) -> None:
    ali, sara = duo
    s = ledger.record_settlement(sara, sender_id=sara.pk, receiver_id=ali.pk, amount=Money(500))
    client = APIClient()
    client.force_authenticate(sara.user)
    res = client.post(reverse("settlement-pay", args=[ali.circle_id, s.pk]))
    assert res.status_code == 200
    callback = anon.get(res.data["payment_url"].replace("http://testserver", ""))
    assert callback.status_code == 302 and "payment=success" in callback["Location"]


def _zarinpal(handler) -> ZarinpalGateway:
    return ZarinpalGateway(
        "MID", sandbox=True, client=httpx.Client(transport=httpx.MockTransport(handler))
    )


def test_zarinpal_adapter_start_and_verify() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("request.json"):
            return httpx.Response(
                200, json={"data": {"code": 100, "authority": "A00123"}, "errors": []}
            )
        return httpx.Response(200, json={"data": {"code": 100, "ref_id": 987}, "errors": []})

    gw = _zarinpal(handler)
    started = gw.start(amount=Money(10_000), description="d", callback_url="http://cb")
    assert started.redirect_url == "https://sandbox.zarinpal.com/pg/StartPay/A00123"
    assert gw.verify(authority="A00123", amount=Money(10_000)) == "987"


def test_zarinpal_errors_become_payment_failed() -> None:
    gw = _zarinpal(lambda r: httpx.Response(200, json={"data": [], "errors": {"code": -9}}))
    with pytest.raises(PaymentFailed):
        gw.start(amount=Money(1), description="d", callback_url="http://cb")
