"""`Idempotency-Key` support for non-idempotent POSTs.

The record is inserted in the *same* transaction as the work: a concurrent duplicate hits the unique
constraint (409), a failed attempt rolls the record back so the client can safely retry.
"""

from collections.abc import Callable

from django.db import IntegrityError, transaction
from rest_framework.request import Request
from rest_framework.response import Response

from .exceptions import Conflict
from .models import IdempotencyRecord


def idempotent(request: Request, work: Callable[[], Response]) -> Response:
    if not (key := request.headers.get("Idempotency-Key")):
        return work()
    scope = f"{request.user.pk}:{request.method}:{request.path}"
    if done := IdempotencyRecord.objects.filter(key=key, scope=scope, status__isnull=False).first():
        return Response(done.body, status=done.status)
    try:
        with transaction.atomic():
            record = IdempotencyRecord.objects.create(key=key, scope=scope)
            response = work()
            record.status, record.body = response.status_code, response.data
            record.save(update_fields=["status", "body"])
            return response
    except IntegrityError as exc:
        raise Conflict("درخواست تکراری در حال پردازش است", code="idempotency_conflict") from exc
