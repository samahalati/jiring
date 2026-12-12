import uuid
from datetime import date
from typing import cast

from django.http import HttpResponse
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.core import places
from apps.core.api import validated
from apps.core.exceptions import ValidationFailed
from apps.safar import ics, nowruz, selectors, services, templates
from apps.safar.models import ItineraryItem, PackingItem, Reservation, Trip

from .crud import TAG, child_views, trip_of
from .serializers import (
    ItinerarySerializer,
    NowruzSerializer,
    PackingSerializer,
    PackingSuggestionSerializer,
    PlaceSearchSerializer,
    PollCreateSerializer,
    PollSerializer,
    ReservationSerializer,
    TripCreateSerializer,
    TripDetailSerializer,
    TripSerializer,
    VoteSerializer,
)

ItineraryList, ItineraryDetail = child_views(ItineraryItem, ItinerarySerializer, "itinerary")
PackingList, PackingDetail = child_views(PackingItem, PackingSerializer, "packing")
ReservationList, ReservationDetail = child_views(Reservation, ReservationSerializer, "reservations")


def _detail(trip: Trip) -> Response:
    ctx = {"summary": selectors.summary(trip)}
    return Response(TripDetailSerializer(trip, context=ctx).data)


class TripListView(APIView):
    @extend_schema(tags=TAG, responses=TripSerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = circles.membership_of(cast(User, request.user), circle_id)
        return Response(TripSerializer(selectors.trips(me.circle), many=True).data)

    @extend_schema(tags=TAG, request=TripCreateSerializer, responses={201: TripSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = circles.membership_of(cast(User, request.user), circle_id)
        trip = services.create_trip(me, **validated(TripCreateSerializer, request))
        return Response(TripSerializer(trip).data, status=status.HTTP_201_CREATED)


class TripDetailView(APIView):
    @extend_schema(tags=TAG, responses=TripDetailSerializer)
    def get(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
        return _detail(trip_of(request, circle_id, trip_id)[1])

    @extend_schema(tags=TAG, request=TripSerializer, responses=TripDetailSerializer)
    def patch(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        return _detail(
            services.update_trip(me, trip, **validated(TripSerializer, request, partial=True))
        )

    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        services.delete_trip(me, trip)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReservationShareView(APIView):
    @extend_schema(tags=TAG, request=None, responses=ReservationSerializer)
    def post(
        self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
    ) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        reservation = trip.reservations.filter(pk=pk).first()
        if reservation is None:
            raise ValidationFailed("رزرو پیدا نشد", code="reservation_not_found")
        return Response(
            ReservationSerializer(services.share_reservation_cost(me, reservation)).data
        )


class PollListView(APIView):
    @extend_schema(tags=TAG, responses=PollSerializer(many=True))
    def get(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        return Response(PollSerializer(selectors.polls(trip), many=True, context={"me": me}).data)

    @extend_schema(tags=TAG, request=PollCreateSerializer, responses={201: PollSerializer})
    def post(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        poll = services.create_poll(me, trip, **validated(PollCreateSerializer, request))
        data = PollSerializer(selectors.get_poll(trip, poll.pk), context={"me": me}).data
        return Response(data, status=status.HTTP_201_CREATED)


class PollDetailView(APIView):
    @extend_schema(tags=TAG, responses={204: None})
    def delete(
        self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
    ) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        services.delete_poll(me, selectors.get_poll(trip, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class PollVoteView(APIView):
    @extend_schema(tags=TAG, request=VoteSerializer, responses=PollSerializer)
    def post(
        self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
    ) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        services.vote(
            me, selectors.get_poll(trip, pk), validated(VoteSerializer, request)["option_ids"]
        )
        return Response(PollSerializer(selectors.get_poll(trip, pk), context={"me": me}).data)


class PollCloseView(APIView):
    @extend_schema(tags=TAG, request=None, responses=PollSerializer)
    def post(
        self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID, pk: uuid.UUID
    ) -> Response:
        me, trip = trip_of(request, circle_id, trip_id)
        services.close_poll(me, selectors.get_poll(trip, pk))
        return Response(PollSerializer(selectors.get_poll(trip, pk), context={"me": me}).data)


class TripCalendarView(APIView):
    @extend_schema(tags=TAG, responses={(200, "text/calendar"): bytes})
    def get(self, request: Request, circle_id: uuid.UUID, trip_id: uuid.UUID) -> HttpResponse:
        _, trip = trip_of(request, circle_id, trip_id)
        response = HttpResponse(
            ics.trip_calendar(trip, timezone.now()), content_type="text/calendar; charset=utf-8"
        )
        response["Content-Disposition"] = 'attachment; filename="trip.ics"'
        return response


class PackingSuggestView(APIView):
    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("kind", str, required=False)],
        responses=PackingSuggestionSerializer(many=True),
    )
    def get(self, request: Request) -> Response:
        items = templates.suggest(request.query_params.get("kind", "other"))
        return Response([{"title": t, "qty": q} for t, q in items])


class NowruzView(APIView):
    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("year", int, required=False, description="Jalali year")],
        responses=NowruzSerializer,
    )
    def get(self, request: Request) -> Response:
        try:
            year = int(request.query_params.get("year") or nowruz.upcoming_year(date.today()))
        except ValueError as exc:
            raise ValidationFailed("سال نامعتبر", code="bad_year") from exc
        if not 1300 <= year <= 1500:
            raise ValidationFailed("سال نامعتبر", code="bad_year")
        return Response(NowruzSerializer().to_representation(nowruz.overview(year)))  # type: ignore[arg-type]


class PlaceSearchView(APIView):
    """Place suggestions for the itinerary form. `enabled: false` tells the UI to stay free-text."""

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter(n, str, required=False) for n in ("q", "lat", "lng")],
        responses=PlaceSearchSerializer,
    )
    def get(self, request: Request) -> Response:
        p = request.query_params
        try:
            near = (float(p["lat"]), float(p["lng"])) if "lat" in p and "lng" in p else None
        except ValueError:
            near = None
        found = places.search(p.get("q", ""), near) if places.enabled() else []
        return Response({"enabled": places.enabled(), "results": found})
