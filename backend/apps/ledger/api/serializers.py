from typing import Any

from rest_framework import serializers

from apps.core.money import MAX_RIALS, Money
from apps.ledger.models import Category, Expense, Settlement
from apps.ledger.splits import split_kinds


class LineSerializer(serializers.Serializer[None]):
    member = serializers.UUIDField(source="member_id")
    amount = serializers.IntegerField(min_value=0)


class ExpenseSerializer(serializers.ModelSerializer[Expense]):
    payers = LineSerializer(many=True, read_only=True)
    shares = LineSerializer(many=True, read_only=True)
    created_by = serializers.UUIDField(source="created_by_id", read_only=True)
    replaces = serializers.UUIDField(source="replaces_id", read_only=True)
    voided = serializers.SerializerMethodField()

    class Meta:
        model = Expense
        fields = (
            "id", "description", "amount", "category", "tag", "spent_on", "note", "created_by",
            "split_kind", "split_input", "voided", "replaces", "payers", "shares", "created_at",
        )  # fmt: skip

    def get_voided(self, obj: Expense) -> bool:
        return obj.voided_at is not None


class PayerInSerializer(serializers.Serializer[None]):
    member = serializers.UUIDField()
    amount = serializers.IntegerField(min_value=1, max_value=MAX_RIALS)


class ExpenseInSerializer(serializers.Serializer[None]):
    description = serializers.CharField(max_length=120)
    amount = serializers.IntegerField(min_value=1, max_value=MAX_RIALS, help_text="Rials")
    category = serializers.ChoiceField(Category.choices, default=Category.OTHER)
    spent_on = serializers.DateField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=500)
    paid_by = PayerInSerializer(many=True, required=False)
    split_kind = serializers.ChoiceField(split_kinds(), default="equal")
    split = serializers.DictField(required=False)

    def service_kwargs(self) -> dict[str, Any]:
        """Validated API data -> `services.add_expense` kwargs (shared by POST and PATCH)."""
        d = dict(self.validated_data)
        out: dict[str, Any] = {
            k: d[k] for k in ("description", "category", "spent_on", "note") if k in d
        }
        if "amount" in d:
            out["amount"] = Money(d["amount"])
        if "paid_by" in d:
            out["paid_by"] = {p["member"]: Money(p["amount"]) for p in d["paid_by"]}
        if "split_kind" in d:
            out["split_kind"] = d["split_kind"]
        if "split" in d:
            out["split_input"] = d["split"]
        return out


class SettlementSerializer(serializers.ModelSerializer[Settlement]):
    sender = serializers.UUIDField(source="sender_id")
    receiver = serializers.UUIDField(source="receiver_id")

    class Meta:
        model = Settlement
        fields = (
            "id",
            "sender",
            "receiver",
            "amount",
            "method",
            "status",
            "confirmed_at",
            "created_at",
        )
        read_only_fields = ("id", "status", "confirmed_at", "created_at")


class SettlementInSerializer(serializers.Serializer[None]):
    sender = serializers.UUIDField()
    receiver = serializers.UUIDField()
    amount = serializers.IntegerField(min_value=1, max_value=MAX_RIALS)
    method = serializers.ChoiceField(Settlement.Method.choices, default=Settlement.Method.CASH)


class BalanceSerializer(serializers.Serializer[None]):
    member = serializers.UUIDField()
    display_name = serializers.CharField()
    balance = serializers.IntegerField()


class CategoryTotalSerializer(serializers.Serializer[None]):
    category = serializers.CharField()
    total = serializers.IntegerField()
    n = serializers.IntegerField()


class MemberTotalSerializer(serializers.Serializer[None]):
    member = serializers.UUIDField()
    total = serializers.IntegerField()


class SummarySerializer(serializers.Serializer[None]):
    total = serializers.IntegerField()
    count = serializers.IntegerField()
    by_category = CategoryTotalSerializer(many=True)
    by_member_paid = MemberTotalSerializer(many=True)
    by_member_owed = MemberTotalSerializer(many=True)


class TransferSerializer(serializers.Serializer[None]):
    sender = serializers.UUIDField()
    receiver = serializers.UUIDField()
    amount = serializers.IntegerField()
