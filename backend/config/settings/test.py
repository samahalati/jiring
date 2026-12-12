from .base import *  # noqa: F403
from .base import env

SECRET_KEY = "test-secret"  # noqa: S105
# sqlite in memory by default (fast); CI also runs the suite on Postgres via TEST_DATABASE_URL.
DATABASES = {"default": env.db("TEST_DATABASE_URL", default="sqlite://:memory:")}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
SMS_BACKEND = "memory"
PLACES_BACKEND = "fake"
WEATHER_BACKEND = "fake"
PUSH_BACKEND = "fake"
VAPID_PUBLIC_KEY = "BTestPublicKey"
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {"anon": "10000/min", "user": "10000/min", "otp": "10000/min"},
}
SIMPLE_JWT = {**SIMPLE_JWT, "SIGNING_KEY": "test-signing-key-at-least-32-bytes-long!!"}  # noqa: F405
