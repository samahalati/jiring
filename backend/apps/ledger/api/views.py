import csv
import uuid
from collections.abc import Iterator
from datetime import date
from typing import cast

from django.http import StreamingHttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.circles.models import Membership
from apps.core.api import cursor_schema, keyset_paginate, paginate, paginated_schema, validated
from apps.core.idempotency import idempotent
from apps.core.money import Money
from apps.core.validation import csv_cell
from apps.ledger import recurring, selectors, services
from apps.ledger.splits import split_kinds

from .serializers import (
    BalanceSerializer,
    BudgetInSerializer,
    BudgetStatusSerializer,
    ExpenseInSerializer,
    ExpenseSerializer,
    RecurringInSerializer,
    RecurringPatchSerializer,
    RecurringSerializer,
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
        responses=cursor_schema(ExpenseSerializer),
        parameters=[
            OpenApiParameter(n, str, required=False)
            for n in (
                "category",
                "member",
                "date_from",
                "date_to",
                "q",
                "include_voided",
                "tag",
                "cursor",
            )
        ]
        + [OpenApiParameter("limit", int, required=False)],
    )
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me, p = _member(request, circle_id), request.query_params
        f = selectors.ExpenseFilter(
            category=p.get("category"),
            member=uuid.UUID(p["member"]) if p.get("member") else None,
            date_from=date.fromisoformat(p["date_from"]) if p.get("date_from") else None,
            date_to=date.fromisoformat(p["date_to"]) if p.get("date_to") else None,
            q=p.get("q"),
            tag=p.get("tag"),
            include_voided=p.get("include_voided") == "true",
        )
        return keyset_paginate(
            request,
            selectors.expenses(me.circle, f),
            ExpenseSerializer,
            keys=("spent_on", "created_at", "id"),
        )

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
    @extend_schema(tags=TAG, operation_id="expense_detail", responses=ExpenseSerializer)
    def get(self, request: Request, circle_id: uuid.UUID, expense_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        return Response(ExpenseSerializer(selectors.get_expense(me.circle, expense_id)).data)

    @extend_schema(tags=TAG, request=ExpenseInSerializer, responses=ExpenseSerializer)
    def patch(self, request: Request, circle_id: uuid.UUID, expense_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        ser = ExpenseInSerializer(data=request.data, partial=True)
        ser.is_valid(raise_exception=True)

        def edit() -> Response:
            # keyed: a retry after a lost reply replays this result instead of reporting a conflict
            expense = services.edit_expense(
                me, selectors.get_expense(me.circle, expense_id), **ser.service_kwargs()
            )
            return Response(ExpenseSerializer(expense).data)

        return idempotent(request, edit)

    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, expense_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        services.void_expense(me, selectors.get_expense(me.circle, expense_id), strict=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class _Echo:
    def write(self, value: str) -> str:
        return value


class ExpenseExportView(APIView):
    """Streams the CSV in chunks: constant memory however many expenses the circle has."""

    @extend_schema(tags=TAG, responses={200: bytes})
    def get(self, request: Request, circle_id: uuid.UUID) -> StreamingHttpResponse:
        me = _member(request, circle_id)
        names = {m.pk: m.display_name for m in circles.members_of(me.circle)}
        writer = csv.writer(_Echo())

        def rows() -> Iterator[str]:
            yield "\ufeff"  # BOM so Excel opens Persian text correctly
            yield writer.writerow(
                ["date", "description", "category", "amount_rial", "paid_by", "participants"]
            )
            for spent_on, description, category, amount, payers, shares in selectors.export_rows(
                me.circle
            ):
                yield writer.writerow(
                    map(csv_cell, (
                        spent_on, description, category, amount,
                        "; ".join(names.get(m, "?") for m in payers),
                        "; ".join(names.get(m, "?") for m in shares),
                    ))
                )  # fmt: skip

        response = StreamingHttpResponse(rows(), content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="expenses.csv"'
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


class RecurringListView(APIView):
    @extend_schema(tags=TAG, responses=RecurringSerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        return Response(RecurringSerializer(selectors.recurring_of(me.circle), many=True).data)

    @extend_schema(tags=TAG, request=RecurringInSerializer, responses={201: RecurringSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        ser = RecurringInSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        rec = recurring.create(me, **ser.service_kwargs())
        return Response(RecurringSerializer(rec).data, status=status.HTTP_201_CREATED)


class RecurringDetailView(APIView):
    @extend_schema(
        tags=TAG,
        request=RecurringPatchSerializer,
        responses=RecurringSerializer,
    )
    def patch(self, request: Request, circle_id: uuid.UUID, recurring_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        active = validated(RecurringPatchSerializer, request)["active"]
        rec = recurring.set_active(me, recurring.get(circle_id, recurring_id), active)
        return Response(RecurringSerializer(rec).data)

    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, recurring_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        recurring.remove(me, recurring.get(circle_id, recurring_id))
        return Response(status=status.HTTP_204_NO_CONTENT)


def _budgets(me: Membership) -> Response:
    return Response(selectors.budget_status(me.circle, timezone.localdate()))


class BudgetListView(APIView):
    @extend_schema(tags=TAG, responses=BudgetStatusSerializer)
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        return _budgets(_member(request, circle_id))

    @extend_schema(tags=TAG, request=BudgetInSerializer, responses=BudgetStatusSerializer)
    def put(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = _member(request, circle_id)
        data = validated(BudgetInSerializer, request)
        services.set_budget(me, category=data["category"], limit=Money(data["limit"]))
        return _budgets(me)


class BudgetDetailView(APIView):
    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, category: str) -> Response:
        services.remove_budget(_member(request, circle_id), category=category)
        return Response(status=status.HTTP_204_NO_CONTENT)
