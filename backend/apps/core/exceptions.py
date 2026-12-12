"""Domain errors. Services raise these; the API layer maps them to HTTP in one place."""


class DomainError(Exception):
    code = "domain_error"
    http_status = 400

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        details: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message or self.__class__.__name__)
        self.message = message
        self.details = details
        if code:
            self.code = code


class NotFound(DomainError):
    code, http_status = "not_found", 404


class PermissionDenied(DomainError):
    code, http_status = "permission_denied", 403


class Conflict(DomainError):
    code, http_status = "conflict", 409


class RateLimited(DomainError):
    code, http_status = "rate_limited", 429


class ValidationFailed(DomainError):
    code, http_status = "validation_failed", 422
