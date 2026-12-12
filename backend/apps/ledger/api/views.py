import csv
import uuid
from datetime import date
from typing import cast

from django.http import HttpResponse
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.circles.models import Membership
from apps.core.api import paginate, paginated_schema, validated
from apps.core.idempotency import idempotent
from apps.core.money import Money
from apps.ledger import selectors, services
from apps.ledger.splits import split_kinds

from .serializers import (
    BalanceSerializer,
    ExpenseInSerializer,
    ExpenseSerializer,
    SettlementInSerializer,
    SettlementSerializer,
    SummarySerializer,
    TransferSerializer,
)

TAG = ["ledger"]


def _member(request: Request, circle_id: uuid.UUID) -> Membership:
    return circles.membership_of(cast(User, request.user), circle_id)


class ExpenseListView(APIView):
    @extend_schema(
        tags=TAG,
        responses=paginated_schema(ExpenseSerializer),
        parameters=[
            OpenApiParameter(n, str, required=False)
            for n in ("category", "member", "date_from", "date_to", "q", "include_voided")
        ],
    )
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me, p = _member(request, circle_id), request.query_params
        f = selectors.ExpenseFilter(
            category=p.get("category"),
            member=uuid.UUID(p["member"]) if p.get("member") else None,
            date_from=date.fromisoformat(p["date_from"]) if p.get("date_from") else None,
            date_to=date.fromisoformat(p["date_to"]) if p.get("date_to") else None,
            q=p.get("q"),
            include_voided=p.get("include_voided") == "true",
        )
        return paginate(request, selectors.expenses(me.circle, f), ExpenseSerializer)

    @extend_schema(tags=TAG, request=ExpenseInSerializer, responses={201: ExpenseSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        ser = ExpenseInSerializer(data=request.data)
        ser.is_valid(raise_exception=True)

        def create() -> Response:
            expense = services.add_expense(me, **ser.service_kwargs())
            return Response(ExpenseSerializer(expense).data, status=status.HTTP_201_CREATED)

        return idempotent(request, create)


class ExpenseDetailView(APIView):
    @extend_schema(tags=TAG, responses=ExpenseSerializer)
    def get(self, request: Request, circle_id: uuid.UUID, expense_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        return Response(ExpenseSerializer(selectors.get_expense(me.circle, expense_id)).data)

    @extend_schema(tags=TAG, request=ExpenseInSerializer, responses=ExpenseSerializer)
    def patch(self, request: Request, circle_id: uuid.UUID, expense_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        ser = ExpenseInSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        expense = services.edit_expense(
            me, selectors.get_expense(me.circle, expense_id), **ser.service_kwargs()
        )
        return Response(ExpenseSerializer(expense).data)

    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, expense_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        services.void_expense(me, selectors.get_expense(me.circle, expense_id))
        return Response(status=status.HTTP_204_NO_CONTENT)


class ExpenseExportView(APIView):
    @extend_schema(tags=TAG, responses={200: bytes})
    def get(self, request: Request, circle_id: uuid.UUID) -> HttpResponse:
        me = _member(request, circle_id)
        names = {m.pk: m.display_name for m in circles.members_of(me.circle)}
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="expenses.csv"'
        response.write("﻿")  # BOM so Excel opens Persian text correctly
        out = csv.writer(response)
        out.writerow(["date", "description", "category", "amount_rial", "paid_by", "participants"])
        for e in selectors.expenses(me.circle):
            out.writerow([
                e.spent_on, e.description, e.category, e.amount,
                "; ".join(names.get(p.member_id, "?") for p in e.payers.all()),
                "; ".join(names.get(s.member_id, "?") for s in e.shares.all()),
            ])  # fmt: skip
        return response


class BalanceView(APIView):
    @extend_schema(tags=TAG, responses=BalanceSerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        net = selectors.balances(me.circle)
        rows = [
            {"member": m.pk, "display_name": m.display_name, "balance": net[m.pk].rials}
            for m in circles.members_of(me.circle)
        ]
        return Response(sorted(rows, key=lambda r: -r["balance"]))


class SettleUpPlanView(APIView):
    @extend_schema(tags=TAG, responses=TransferSerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        return Response(services.suggested_plan(_member(request, circle_id)))


class SummaryView(APIView):
    @extend_schema(tags=TAG, responses=SummarySerializer)
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        return Response(selectors.spending_summary(_member(request, circle_id).circle))


class SplitKindsView(APIView):
    @extend_schema(
        tags=TAG,
        responses=inline_serializer(
            "SplitKinds", {"kinds": serializers.ListField(child=serializers.CharField())}
        ),
    )
    def get(self, request: Request) -> Response:
        return Response({"kinds": split_kinds()})


class SettlementListView(APIView):
    @extend_schema(tags=TAG, responses=paginated_schema(SettlementSerializer))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        return paginate(request, me.circle.settlements.all(), SettlementSerializer)

    @extend_schema(tags=TAG, request=SettlementInSerializer, responses={201: SettlementSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        data = validated(SettlementInSerializer, request)
        settlement = services.record_settlement(
            me,
            sender_id=data["sender"],
            receiver_id=data["receiver"],
            amount=Money(data["amount"]),
            method=data["method"],
        )
        return Response(SettlementSerializer(settlement).data, status=status.HTTP_201_CREATED)


class SettlementActionView(APIView):
    """`confirm` / `reject` are the only two transitions a settlement allows."""

    action: str = ""

    @extend_schema(tags=TAG, request=None, responses=SettlementSerializer)
    def post(self, request: Request, circle_id: uuid.UUID, settlement_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        settlement = selectors.get_settlement(me.circle, settlement_id)
        do = {"confirm": services.confirm_settlement, "reject": services.reject_settlement}[
            self.action
        ]
        return Response(SettlementSerializer(do(me, settlement)).data)
