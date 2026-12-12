"""Authentication use-cases. Views call these; nothing here knows about HTTP."""

from __future__ import annotations

import hashlib
import hmac
import secrets

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import RateLimited, ValidationFailed
from apps.core.phone import InvalidPhoneNumber, normalize_phone, to_ascii_digits

from .models import User
from .tasks import send_otp_sms


def _cfg() -> dict[str, int]:
    return settings.OTP


def _key(kind: str, phone: str) -> str:
    return f"otp:{kind}:{phone}"


def _digest(phone: str, code: str) -> str:
    msg = f"{phone}:{code}".encode()
    return hmac.new(settings.SECRET_KEY.encode(), msg, hashlib.sha256).hexdigest()


def _bump(key: str, ttl: int) -> int:
    """Atomically increment a counter that expires `ttl` seconds after its first hit."""
    cache.add(key, 0, ttl)
    return cache.incr(key)


def _normalize(raw_phone: str) -> str:
    try:
        return normalize_phone(raw_phone)
    except InvalidPhoneNumber as exc:
        raise ValidationFailed(str(exc), code="invalid_phone") from exc


def request_otp(phone: str) -> None:
    """Issue a code. Rate limited per phone: a resend cooldown and an hourly cap."""
    phone, cfg = _normalize(phone), _cfg()
    if not cache.add(_key("cooldown", phone), 1, cfg["RESEND_COOLDOWN_SECONDS"]):
        raise RateLimited("لطفاً کمی بعد دوباره تلاش کنید", code="otp_cooldown")
    if _bump(_key("hourly", phone), 3600) > cfg["MAX_REQUESTS_PER_HOUR"]:
        raise RateLimited("تعداد درخواست‌ها بیش از حد مجاز است", code="otp_hourly_limit")

    code = settings.OTP_FIXED_CODE or "".join(
        secrets.choice("0123456789") for _ in range(cfg["LENGTH"])
    )
    cache.set(_key("code", phone), _digest(phone, code), cfg["TTL_SECONDS"])
    cache.delete(_key("attempts", phone))
    send_otp_sms.delay(phone, code)


def verify_otp(phone: str, code: str) -> tuple[User, dict[str, str]]:
    """Check the code; on success create the user on first login and return JWTs."""
    phone, cfg = _normalize(phone), _cfg()
    code = to_ascii_digits(code).strip()
    attempts_key = _key("attempts", phone)
    if _bump(attempts_key, cfg["TTL_SECONDS"]) > cfg["MAX_VERIFY_ATTEMPTS"]:
        cache.delete(_key("code", phone))
        raise RateLimited("تلاش‌های ناموفق زیاد بود؛ کد جدید بگیرید", code="otp_attempts")

    expected = cache.get(_key("code", phone))
    if expected is None or not hmac.compare_digest(expected, _digest(phone, code)):
        raise ValidationFailed("کد وارد شده نادرست یا منقضی است", code="otp_invalid")

    cache.delete_many([_key("code", phone), attempts_key])
    with transaction.atomic():
        user = User.objects.filter(phone=phone).first() or User.objects.create_user(phone=phone)
    refresh = RefreshToken.for_user(user)
    return user, {"access": str(refresh.access_token), "refresh": str(refresh)}


def update_profile(user: User, *, display_name: str) -> User:
    user.display_name = display_name.strip()
    user.save(update_fields=["display_name", "updated_at"])
    return user


def logout(refresh: str) -> None:
    """Blacklist the refresh token. Idempotent: an invalid/expired token is already unusable."""
    try:
        RefreshToken(refresh).blacklist()  # type: ignore[arg-type]
    except TokenError:
        return
