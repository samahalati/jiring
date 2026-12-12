import pytest

from apps.core.phone import InvalidPhoneNumber, normalize_phone


@pytest.mark.parametrize(
    "raw",
    [
        "09121234567",
        "9121234567",
        "+98 912 123 4567",
        "00989121234567",
        "۰۹۱۲۱۲۳۴۵۶۷",
        "0912-123-4567",
    ],
)
def test_normalizes_to_e164(raw: str) -> None:
    assert normalize_phone(raw) == "+989121234567"


@pytest.mark.parametrize("raw", ["", "abc", "0212345678", "091212345", "+1 202 555 0100"])
def test_rejects_non_mobile(raw: str) -> None:
    with pytest.raises(InvalidPhoneNumber):
        normalize_phone(raw)
