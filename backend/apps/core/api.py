"""One uniform error envelope: {"error": {"code": ..., "message": ..., "details": ...}}."""

from typing import Any, cast

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.views import exception_handler as drf_exception_handler

from .exceptions import DomainError


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, DomainError):
        return Response(
            {"error": {"code": exc.code, "message": exc.message, "details": None}},
            status=exc.http_status,
        )
    response = drf_exception_handler(exc, context)
    if response is not None:
        code = getattr(exc, "default_code", "error")
        response.data = {
            "error": {
                "code": code,
                "message": str(getattr(exc, "detail", "")),
                "details": response.data,
            }
        }
    return response


def validated[S: BaseSerializer[Any]](serializer_cls: type[S], request: Request) -> dict[str, Any]:
    """Validate `request.data` with a serializer and return the clean data (422-style on error)."""
    serializer = serializer_cls(data=request.data)
    serializer.is_valid(raise_exception=True)
    return cast(dict[str, Any], serializer.validated_data)
