from .exceptions import ValidationFailed


def clean_name(raw: str, *, field: str) -> str:
    """Trim a user-supplied name; reject blank ones (one rule, used by every service)."""
    if not (name := raw.strip()):
        raise ValidationFailed(f"{field} نباید خالی باشد", code="empty_name")
    return name


_FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r")


def csv_cell(value: object) -> object:
    """Neutralise spreadsheet formula injection: text starting with = + - @ (or tab/CR) is
    prefixed with an apostrophe so Excel/Sheets show it as text instead of running it.
    Numbers pass through untouched."""
    if isinstance(value, str) and value.startswith(_FORMULA_TRIGGERS):
        return "'" + value
    return value
