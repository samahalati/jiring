import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.accounts.sms import MemorySmsSender
from tests.factories import UserFactory


@pytest.fixture(autouse=True)
def _clean_state() -> None:
    cache.clear()
    MemorySmsSender.outbox.clear()


@pytest.fixture
def user() -> User:
    return UserFactory()


@pytest.fixture
def api(user: User) -> APIClient:
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def anon() -> APIClient:
    return APIClient()
