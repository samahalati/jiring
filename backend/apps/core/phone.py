"""Iranian mobile number normalisation (the phone number *is* the user's identity)."""

import re

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def to_ascii_digits(raw: str) -> str:
    """Persian (۰-۹) and Arabic-Indic (٠-٩) digits -> 0-9. Users type either keyboard."""
    return raw.translate(_DIGITS)


_MOBILE = re.compile(r"^9\d{9}$")


class InvalidPhoneNumber(ValueError):
    pass


def normalize_phone(raw: str) -> str:
    """Return the canonical E.164 form `+989XXXXXXXXX`, or raise `InvalidPhoneNumber`.

    Accepts `09121234567`, `9121234567`, `+98 912 123 4567`, `0098912...`, Persian digits.
    """
    digits = re.sub(r"[\s\-()]", "", to_ascii_digits(raw))
    for prefix in ("+98", "0098", "98", "0"):
        if digits.startswith(prefix) and _MOBILE.match(digits[len(prefix) :]):
            return f"+98{digits[len(prefix) :]}"
    if _MOBILE.match(digits):
        return f"+98{digits}"
    raise InvalidPhoneNumber("شماره موبایل معتبر نیست")
