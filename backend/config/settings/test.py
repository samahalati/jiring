from .base import *  # noqa: F403

SECRET_KEY = "test-secret"  # noqa: S105
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
SMS_BACKEND = "memory"
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    "DEFAULT_THROTTLE_RATES": {"anon": "10000/min", "user": "10000/min", "otp": "10000/min"},
}
SIMPLE_JWT = {**SIMPLE_JWT, "SIGNING_KEY": "test-signing-key-at-least-32-bytes-long!!"}  # noqa: F405
