from typing import Any, ClassVar

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.core.money import MAX_RIALS
from apps.safar.models import ItineraryItem, PackingItem, Poll, Reservation, Trip


class TripSerializer(serializers.ModelSerializer[Trip]):
    class Meta:
        model = Trip
        fields: tuple[str, ...] = (
            "id", "title", "destination", "kind", "start_date", "end_date",
            "budget", "status", "created_by", "created_at",
        )  # fmt: skip
        read_only_fields = ("id", "created_by", "created_at")
        extra_kwargs: ClassVar[dict[str, Any]] = {"budget": {"max_value": MAX_RIALS}}


class TripCreateSerializer(TripSerializer):
    with_packing = serializers.BooleanField(default=True, write_only=True)

    class Meta(TripSerializer.Meta):
        fields = (*TripSerializer.Meta.fields, "with_packing")


class MemberTotalSerializer(serializers.Serializer[None]):
    member = serializers.UUIDField()
    total = serializers.IntegerField()


class TripSummarySerializer(serializers.Serializer[None]):
    budget = serializers.IntegerField(allow_null=True)
    planned = serializers.IntegerField()
    actual = serializers.IntegerField()
    remaining = serializers.IntegerField(allow_null=True)
    over_budget = serializers.BooleanField()
    planned_days = serializers.IntegerField()
    packing_total = serializers.IntegerField()
    packing_done = serializers.IntegerField()
    paid_by = MemberTotalSerializer(many=True)


class TripDetailSerializer(TripSerializer):
    summary = serializers.SerializerMethodField()

    class Meta(TripSerializer.Meta):
        fields = (*TripSerializer.Meta.fields, "summary")

    @extend_schema_field(TripSummarySerializer)
    def get_summary(self, obj: Trip) -> dict[str, Any]:
        return self.context["summary"]  # type: ignore[no-any-return]


def _child(
    model: type, field_names: tuple[str, ...], name: str
) -> type[serializers.ModelSerializer[Any]]:
    bounds = {  # a DB CHECK would be a 500; reject out-of-range input as a 422 instead
        "est_cost": {"max_value": MAX_RIALS},
        "lat": {"min_value": -90, "max_value": 90},
        "lng": {"min_value": -180, "max_value": 180},
    }
    meta = type(
        "Meta",
        (),
        {
            "model": model,
            "fields": ("id", *field_names),
            "read_only_fields": ("id",),
            "extra_kwargs": {k: v for k, v in bounds.items() if k in field_names},
        },
    )
    return type(name, (serializers.ModelSerializer,), {"Meta": meta})


ItinerarySerializer = _child(
    ItineraryItem,
    ("day", "time", "kind", "title", "place", "lat", "lng", "est_cost", "note"),
    "ItineraryItemSerializer",
)
PackingSerializer = _child(
    PackingItem, ("title", "qty", "assignee", "done"), "PackingItemSerializer"
)


class ReservationSerializer(serializers.ModelSerializer[Reservation]):
    class Meta:
        model = Reservation
        fields = ("id", "kind", "title", "code", "amount", "date", "url", "expense")
        read_only_fields = ("id", "expense")
        extra_kwargs: ClassVar[dict[str, Any]] = {"amount": {"max_value": MAX_RIALS}}


class PollOptionSerializer(serializers.Serializer[None]):
    id = serializers.UUIDField()
    label = serializers.CharField()  # type: ignore[assignment]
    votes = serializers.IntegerField()
    voters = serializers.ListField(child=serializers.UUIDField())


class PollSerializer(serializers.ModelSerializer[Poll]):
    closed = serializers.SerializerMethodField()
    options = serializers.SerializerMethodField()
    my_votes = serializers.SerializerMethodField()

    class Meta:
        model = Poll
        fields = ("id", "question", "multiple", "closed", "options", "my_votes", "created_by")

    def get_closed(self, obj: Poll) -> bool:
        return obj.closed_at is not None

    @extend_schema_field(PollOptionSerializer(many=True))
    def get_options(self, obj: Poll) -> list[dict[str, Any]]:
        return [
            {
                "id": o.pk,
                "label": o.label,
                "votes": len(o.votes.all()),
                "voters": [v.member_id for v in o.votes.all()],
            }
            for o in obj.options.all()
        ]

    @extend_schema_field(serializers.ListField(child=serializers.UUIDField()))
    def get_my_votes(self, obj: Poll) -> list[Any]:
        me = self.context["me"]
        return [o.pk for o in obj.options.all() if any(v.member_id == me.pk for v in o.votes.all())]


class PollCreateSerializer(serializers.Serializer[None]):
    question = serializers.CharField(max_length=140)
    options = serializers.ListField(
        child=serializers.CharField(max_length=80), min_length=2, max_length=10
    )
    multiple = serializers.BooleanField(default=False)


class VoteSerializer(serializers.Serializer[None]):
    option_ids = serializers.ListField(child=serializers.UUIDField(), max_length=10)


class NowruzWindowSerializer(serializers.Serializer[None]):
    key = serializers.CharField()
    title = serializers.CharField()
    start = serializers.DateField()
    end = serializers.DateField()
    days = serializers.IntegerField()


class NowruzSerializer(serializers.Serializer[None]):
    year = serializers.IntegerField()
    new_year = serializers.DateField()
    weekday = serializers.CharField()
    holidays = serializers.ListField(child=serializers.DateField())
    windows = NowruzWindowSerializer(many=True)


class PackingSuggestionSerializer(serializers.Serializer[None]):
    title = serializers.CharField()
    qty = serializers.IntegerField()


class PlaceSerializer(serializers.Serializer[None]):
    title = serializers.CharField()
    address = serializers.CharField()
    lat = serializers.FloatField()
    lng = serializers.FloatField()


class PlaceSearchSerializer(serializers.Serializer[None]):
    enabled = serializers.BooleanField()
    results = PlaceSerializer(many=True)
