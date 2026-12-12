import pytest
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts import services
from apps.accounts.models import User
from apps.accounts.sms import KavenegarSmsSender, MemorySmsSender
from apps.core.exceptions import RateLimited, ValidationFailed

PHONE = "09121234567"
E164 = "+989121234567"


def _issued_code() -> str:
    assert MemorySmsSender.outbox, "no SMS was sent"
    return MemorySmsSender.outbox[-1][1]


@pytest.mark.django_db
def test_full_login_flow_creates_user_and_returns_tokens(anon: APIClient) -> None:
    assert anon.post(reverse("otp-request"), {"phone": PHONE}).status_code == 204
    assert MemorySmsSender.outbox[0][0] == E164

    res = anon.post(reverse("otp-verify"), {"phone": PHONE, "code": _issued_code()})
    assert res.status_code == 200
    assert {"access", "refresh", "user"} <= res.data.keys()
    assert User.objects.get(phone=E164).has_usable_password() is False

    anon.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
    me = anon.patch(reverse("me"), {"display_name": "علی"})
    assert me.status_code == 200
    assert me.data["display_name"] == "علی"


@pytest.mark.django_db
def test_second_login_reuses_the_same_user() -> None:
    services.request_otp(PHONE)
    first, _ = services.verify_otp(PHONE, _issued_code())
    from django.core.cache import cache

    cache.clear()
    services.request_otp(PHONE)
    second, _ = services.verify_otp(PHONE, _issued_code())
    assert first.pk == second.pk


@pytest.mark.django_db
def test_code_is_single_use() -> None:
    services.request_otp(PHONE)
    code = _issued_code()
    services.verify_otp(PHONE, code)
    with pytest.raises(ValidationFailed):
        services.verify_otp(PHONE, code)


@pytest.mark.django_db
def test_wrong_code_is_rejected_and_attempts_are_capped() -> None:
    services.request_otp(PHONE)
    real = _issued_code()
    wrong = "000000" if real != "000000" else "111111"
    for _ in range(5):
        with pytest.raises(ValidationFailed):
            services.verify_otp(PHONE, wrong)
    with pytest.raises(RateLimited):  # 6th attempt locks the code, even the right one
        services.verify_otp(PHONE, real)


@pytest.mark.django_db
def test_resend_cooldown() -> None:
    services.request_otp(PHONE)
    with pytest.raises(RateLimited):
        services.request_otp(PHONE)


@pytest.mark.django_db
def test_hourly_cap() -> None:
    from django.core.cache import cache

    for _ in range(5):
        cache.delete(f"otp:cooldown:{E164}")
        services.request_otp(PHONE)
    cache.delete(f"otp:cooldown:{E164}")
    with pytest.raises(RateLimited):
        services.request_otp(PHONE)


@pytest.mark.django_db
def test_invalid_phone_returns_uniform_error_envelope(anon: APIClient) -> None:
    res = anon.post(reverse("otp-request"), {"phone": "123"})
    assert res.status_code == 422
    assert res.data["error"]["code"] == "invalid_phone"


@pytest.mark.django_db
def test_me_requires_authentication(anon: APIClient) -> None:
    assert anon.get(reverse("me")).status_code == 401


def test_kavenegar_adapter_builds_the_lookup_request() -> None:
    import httpx

    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"return": {"status": 200}})

    sender = KavenegarSmsSender(
        "KEY", "jiring-otp", httpx.Client(transport=httpx.MockTransport(handler))
    )
    sender.send_otp(E164, "123456")
    params = dict(seen[0].url.params)
    assert seen[0].url.path == "/v1/KEY/verify/lookup.json"
    assert params == {"receptor": PHONE, "token": "123456", "template": "jiring-otp"}


@pytest.mark.django_db
@pytest.mark.parametrize("persian", [True, False])
def test_code_typed_with_persian_digits_is_accepted(persian: bool) -> None:
    services.request_otp("۰۹۱۲۱۲۳۴۵۶۷")  # Persian phone digits too
    code = _issued_code()
    typed = code.translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")) if persian else code
    user, _ = services.verify_otp("0912 123 4567", f" {typed} ")
    assert user.phone == E164


def _login(anon: APIClient) -> dict[str, str]:
    anon.post(reverse("otp-request"), {"phone": PHONE})
    return dict(anon.post(reverse("otp-verify"), {"phone": PHONE, "code": _issued_code()}).data)


@pytest.mark.django_db
def test_rotated_refresh_token_cannot_be_replayed(anon: APIClient) -> None:
    old = _login(anon)["refresh"]
    first = anon.post(reverse("token-refresh"), {"refresh": old})
    assert first.status_code == 200 and first.data["refresh"] != old
    replay = anon.post(reverse("token-refresh"), {"refresh": old})
    assert replay.status_code == 401  # stolen-then-rotated token is dead


@pytest.mark.django_db
def test_logout_revokes_refresh_and_is_idempotent(anon: APIClient) -> None:
    refresh = _login(anon)["refresh"]
    assert anon.post(reverse("logout"), {"refresh": refresh}).status_code == 204
    assert anon.post(reverse("logout"), {"refresh": refresh}).status_code == 204
    assert anon.post(reverse("logout"), {"refresh": "garbage"}).status_code == 204
    assert anon.post(reverse("token-refresh"), {"refresh": refresh}).status_code == 401


@pytest.mark.django_db
def test_otp_endpoints_are_throttled_per_ip(
    anon: APIClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from rest_framework.throttling import ScopedRateThrottle

    monkeypatch.setattr(ScopedRateThrottle, "THROTTLE_RATES", {"otp": "2/min"})
    codes = [
        anon.post(reverse("otp-request"), {"phone": f"0912123456{i}"}).status_code for i in range(3)
    ]
    assert codes == [204, 204, 429]
