from .base import *  # noqa: F403

DEBUG = False
if OTP_FIXED_CODE:  # noqa: F405
    raise RuntimeError("OTP_FIXED_CODE must never be set in production")
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
