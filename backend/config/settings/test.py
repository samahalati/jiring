from .base import *  # noqa: F403

SECRET_KEY = "test-secret"  # noqa: S105
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
CELERY_TASK_ALWAYS_EAGER = True
SMS_BACKEND = "memory"
SIMPLE_JWT = {**SIMPLE_JWT, "SIGNING_KEY": "test-signing-key-at-least-32-bytes-long!!"}  # noqa: F405
