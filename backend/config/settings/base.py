"""Settings shared by every environment. Everything environment-specific comes from env vars."""

from datetime import timedelta
from pathlib import Path

import django_stubs_ext
import environ

django_stubs_ext.monkeypatch()

BASE_DIR = Path(__file__).resolve().parent.parent.parent
env = environ.Env()

SECRET_KEY = env("DJANGO_SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "drf_spectacular",
    "apps.core",
    "apps.accounts",
    "apps.circles",
    "apps.ledger",
    "apps.notifications",
    "apps.payments",
    "apps.safar",
    "apps.ashpazi",
    "apps.emrooz",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]

DATABASES = {"default": env.db("DATABASE_URL", default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "accounts.User"
AUTHENTICATION_BACKENDS = ["django.contrib.auth.backends.ModelBackend"]

LANGUAGE_CODE = "fa"
TIME_ZONE = "Asia/Tehran"
USE_I18N = True
USE_TZ = True
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

REDIS_URL = env("REDIS_URL", default="redis://localhost:6379/0")
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}
}

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework_simplejwt.authentication.JWTAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.api.exception_handler",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 50,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.ScopedRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env("THROTTLE_ANON", default="60/min"),
        "user": env("THROTTLE_USER", default="600/min"),
        "otp": env("THROTTLE_OTP", default="10/min"),  # per IP, on top of the per-phone limits
    },
}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=30),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,  # a stolen, already-rotated refresh token is dead
    "SIGNING_KEY": env("JWT_SIGNING_KEY", default=SECRET_KEY),  # rotate independently of Django
}
SPECTACULAR_SETTINGS = {
    "TITLE": "Jiring API",
    "DESCRIPTION": "جیرینگ: shared expenses, trips, cooking and the city, in one circle.",
    "VERSION": "0.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "IngredientUnitEnum": "apps.ashpazi.models.Ingredient.Unit",
        "MealEnum": "apps.ashpazi.models.MealPlanEntry.Meal",
        "TripKindEnum": "apps.safar.models.Trip.Kind",
        "TripStatusEnum": "apps.safar.models.Trip.Status",
        "ItineraryKindEnum": "apps.safar.models.ItineraryItem.Kind",
        "ReservationKindEnum": "apps.safar.models.Reservation.Kind",
        "RecurringUnitEnum": "apps.ledger.models.RecurringExpense.Unit",
        "RecurringCalendarEnum": "apps.ledger.models.RecurringExpense.Calendar",
        "SettlementStatusEnum": "apps.ledger.models.Settlement.Status",
        "PaymentStatusEnum": "apps.payments.models.Payment.Status",
    },
}
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=["http://localhost:3000"])

# --- Celery -----------------------------------------------------------------
CELERY_BROKER_URL = env("CELERY_BROKER_URL", default=REDIS_URL)
CELERY_RESULT_BACKEND = None  # tasks are fire-and-forget; state lives in the DB (outbox)
CELERY_TASK_ALWAYS_EAGER = env.bool(
    "CELERY_TASK_ALWAYS_EAGER", default=False
)  # dev: run tasks inline, no worker
CELERY_TASK_ACKS_LATE = True
CELERY_TASK_REJECT_ON_WORKER_LOST = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULE = {
    "dispatch-outbox": {"task": "apps.core.tasks.dispatch_outbox", "schedule": 5.0},
    "book-recurring": {"task": "apps.ledger.tasks.book_recurring_expenses", "schedule": 3600.0},
    "push-pending": {"task": "apps.notifications.tasks.push_pending", "schedule": 30.0},
    "purge-idempotency": {"task": "apps.core.tasks.purge_idempotency", "schedule": 24 * 3600.0},
    "refresh-prices": {"task": "apps.ashpazi.tasks.refresh_prices", "schedule": 6 * 3600.0},
}

# --- Jiring -----------------------------------------------------------------
OTP = {
    "LENGTH": 6,
    "TTL_SECONDS": 120,
    "RESEND_COOLDOWN_SECONDS": 60,
    "MAX_REQUESTS_PER_HOUR": 5,
    "MAX_VERIFY_ATTEMPTS": 5,
}
ASHPAZI_PRICE_FEED = env("ASHPAZI_PRICE_FEED", default="")  # URL or file of {ingredient: rials}
# Recipe import from the web: off until the operator lists the https hosts it may read (and, for
# search by name, a results-page URL with "{q}" in it). See apps/ashpazi/crawl.py.
ASHPAZI_CRAWL_HOSTS = env.list("ASHPAZI_CRAWL_HOSTS", default=[])
ASHPAZI_RECIPE_SEARCH_URL = env("ASHPAZI_RECIPE_SEARCH_URL", default="")
PLACES_BACKEND = env("PLACES_BACKEND", default="none")  # none | neshan | fake
NESHAN_API_KEY = env("NESHAN_API_KEY", default="")
WEATHER_BACKEND = env("WEATHER_BACKEND", default="none")  # none | openmeteo | fake
EMROOZ_LAT = env.float("EMROOZ_LAT", default=35.6892)  # Tehran
EMROOZ_LNG = env.float("EMROOZ_LNG", default=51.3890)
PUSH_BACKEND = env("PUSH_BACKEND", default="none")  # none | webpush | fake
VAPID_PUBLIC_KEY = env("VAPID_PUBLIC_KEY", default="")
VAPID_PRIVATE_KEY = env("VAPID_PRIVATE_KEY", default="")
VAPID_SUBJECT = env("VAPID_SUBJECT", default="mailto:admin@example.com")
PAYMENT_GATEWAY = env("PAYMENT_GATEWAY", default="fake")  # fake | zarinpal
ZARINPAL_MERCHANT_ID = env("ZARINPAL_MERCHANT_ID", default="")
ZARINPAL_SANDBOX = env.bool("ZARINPAL_SANDBOX", default=True)
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:3000")
# Demo/e2e only: a fixed OTP so demos need no SMS. Refused outside DEBUG (see prod.py).
OTP_FIXED_CODE = env("OTP_FIXED_CODE", default="")
SMS_BACKEND = env("SMS_BACKEND", default="console")  # console | kavenegar
KAVENEGAR_API_KEY = env("KAVENEGAR_API_KEY", default="")
KAVENEGAR_OTP_TEMPLATE = env("KAVENEGAR_OTP_TEMPLATE", default="jiring-otp")
