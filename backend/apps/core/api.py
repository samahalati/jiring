"""One uniform error envelope: {"error": {"code": ..., "message": ..., "details": ...}}."""

from typing import Any, cast

from rest_framework import serializers
from rest_framework.pagination import LimitOffsetPagination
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


def paginate(request: Request, queryset: Any, serializer_cls: Any) -> Response:
    """Limit/offset pagination in one line for list endpoints."""
    paginator = LimitOffsetPagination()
    page: Any = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response(serializer_cls(page, many=True).data)


_paginated: dict[str, type[serializers.Serializer[Any]]] = {}


def paginated_schema(item: type[BaseSerializer[Any]]) -> type[serializers.Serializer[Any]]:
    """OpenAPI shape of `paginate()`'s output, so the generated TS client is typed correctly."""
    name = f"Paginated{item.__name__.removesuffix('Serializer')}List"
    if name not in _paginated:
        _paginated[name] = type(
            name,
            (serializers.Serializer,),
            {
                "count": serializers.IntegerField(),
                "next": serializers.URLField(allow_null=True),
                "previous": serializers.URLField(allow_null=True),
                "results": item(many=True),
            },
        )
    return _paginated[name]
