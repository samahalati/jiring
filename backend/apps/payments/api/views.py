import uuid
from typing import cast

from django.conf import settings
from django.http import HttpRequest, HttpResponse, HttpResponseRedirect
from django.urls import reverse
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.ledger import selectors as ledger
from apps.payments import services
from apps.payments.models import Payment


class PaymentUrlSerializer(serializers.Serializer[None]):
    payment_url = serializers.URLField()


class PayView(APIView):
    @extend_schema(tags=["payments"], request=None, responses=PaymentUrlSerializer)
    def post(self, request: Request, circle_id: uuid.UUID, settlement_id: uuid.UUID) -> Response:
        me = circles.membership_of(cast(User, request.user), circle_id)
        settlement = ledger.get_settlement(me.circle, settlement_id)
        callback = request.build_absolute_uri(reverse("payment-callback"))
        return Response(
            {"payment_url": services.start_payment(me, settlement, callback_url=callback)}
        )


class CallbackView(APIView):
    """Browser lands here from the bank; we verify server-side and bounce back to the web app."""

    permission_classes = (AllowAny,)
    authentication_classes = ()

    @extend_schema(exclude=True)
    def get(self, request: HttpRequest) -> HttpResponse:
        q = request.GET
        payment = services.complete_payment(q.get("Authority", ""), ok=q.get("Status") == "OK")
        outcome = "success" if payment.status == Payment.Status.PAID else "failed"
        circle_id = payment.settlement.circle_id
        return HttpResponseRedirect(
            f"{settings.FRONTEND_URL}/circles/{circle_id}?payment={outcome}"
        )
