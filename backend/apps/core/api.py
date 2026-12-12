"""One uniform error envelope: {"error": {"code": ..., "message": ..., "details": ...}}."""

import base64
import json
from typing import Any, cast

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import F, Field, Model, QuerySet
from django.db.models.fields.tuple_lookups import TupleLessThan
from rest_framework import serializers
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.views import exception_handler as drf_exception_handler

from .exceptions import DomainError, ValidationFailed


def exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    if isinstance(exc, DomainError):
        return Response(
            {"error": {"code": exc.code, "message": exc.message, "details": exc.details}},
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


def validated[S: BaseSerializer[Any]](
    serializer_cls: type[S], request: Request, *, partial: bool = False
) -> dict[str, Any]:
    """Validate `request.data` with a serializer and return the clean data (422-style on error)."""
    serializer = serializer_cls(data=request.data, partial=partial)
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


# --- keyset (cursor) pagination -------------------------------------------------------------
def _encode_cursor(values: list[Any]) -> str:
    return base64.urlsafe_b64encode(json.dumps([str(v) for v in values]).encode()).decode()


def _decode_cursor(raw: str, model: type[Model], keys: tuple[str, ...]) -> list[Any]:
    try:
        parts = json.loads(base64.urlsafe_b64decode(raw.encode()))
        return [
            cast(Field[Any, Any], model._meta.get_field(k)).to_python(v)
            for k, v in zip(keys, parts, strict=True)
        ]
    except (ValueError, TypeError, DjangoValidationError) as exc:
        raise ValidationFailed("cursor نامعتبر است", code="bad_cursor") from exc


def _seek(keys: tuple[str, ...], after: list[Any]) -> TupleLessThan:
    """`(a, b, c) < (x, y, z)`: one row-value comparison Postgres answers with a pure index range
    scan (the naive `a<x OR (a=x AND b<y) ...` form cannot use the index and is ~20x slower)."""
    return TupleLessThan(tuple(F(k) for k in keys), tuple(after))


def keyset_paginate(
    request: Request, queryset: QuerySet[Any], serializer_cls: Any, keys: tuple[str, ...]
) -> Response:
    """O(page) pagination for big tables: seeks via an index instead of OFFSET-scanning.

    `keys` is a unique, descending sort key (e.g. spent_on, created_at, id). Response:
    `{"next": <opaque cursor>|null, "results": [...]}` - no COUNT(*) over millions of rows.
    """
    limit = min(max(int(request.query_params.get("limit", 50)), 1), 100)
    if raw := request.query_params.get("cursor"):
        queryset = queryset.filter(_seek(keys, _decode_cursor(raw, queryset.model, keys)))
    rows = list(queryset.order_by(*(f"-{k}" for k in keys))[: limit + 1])
    has_more, page = len(rows) > limit, rows[:limit]
    nxt = _encode_cursor([getattr(page[-1], k) for k in keys]) if has_more else None
    return Response({"next": nxt, "results": serializer_cls(page, many=True).data})


def cursor_schema(item: type[BaseSerializer[Any]]) -> type[serializers.Serializer[Any]]:
    """OpenAPI shape of `keyset_paginate()`."""
    name = f"Cursor{item.__name__.removesuffix('Serializer')}Page"
    if name not in _paginated:
        _paginated[name] = type(
            name,
            (serializers.Serializer,),
            {"next": serializers.CharField(allow_null=True), "results": item(many=True)},
        )
    return _paginated[name]
