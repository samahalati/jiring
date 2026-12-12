from .exceptions import ValidationFailed


def clean_name(raw: str, *, field: str) -> str:
    """Trim a user-supplied name; reject blank ones (one rule, used by every service)."""
    if not (name := raw.strip()):
        raise ValidationFailed(f"{field} نباید خالی باشد", code="empty_name")
    return name
