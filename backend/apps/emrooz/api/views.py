import uuid
from typing import cast

import jdatetime
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.core.api import validated
from apps.emrooz import selectors, services, weather

from .serializers import (
    CalendarMonthSerializer,
    CalendarNoteInSerializer,
    DayNoteSerializer,
    MonthQuerySerializer,
    TodaySerializer,
    WeatherResponseSerializer,
)

TAG = ["emrooz"]


class TodayView(APIView):
    @extend_schema(tags=TAG, responses=TodaySerializer)
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = circles.membership_of(cast(User, request.user), circle_id)
        return Response(selectors.today_digest(me, timezone.localdate()))


class WeatherView(APIView):
    """Separate from /today/ so the page never waits on a slow third party."""

    @extend_schema(tags=TAG, responses=WeatherResponseSerializer)
    def get(self, request: Request) -> Response:
        return Response(
            {"enabled": weather.get_provider() is not None, "weather": weather.current()}
        )


class CalendarMonthView(APIView):
    """One Jalali month, day by day. Defaults to the current month."""

    @extend_schema(
        tags=TAG,
        parameters=[OpenApiParameter("year", int, required=False), OpenApiParameter("month", int)],
        responses=CalendarMonthSerializer,
    )
    def get(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = circles.membership_of(cast(User, request.user), circle_id)
        now = jdatetime.date.fromgregorian(date=timezone.localdate())
        query = MonthQuerySerializer(
            data={
                "year": request.query_params.get("year", now.year),
                "month": request.query_params.get("month", now.month),
            }
        )
        query.is_valid(raise_exception=True)
        return Response(selectors.month_view(me, **query.validated_data))


class CalendarNoteListView(APIView):
    @extend_schema(tags=TAG, request=CalendarNoteInSerializer, responses={201: DayNoteSerializer})
    def post(self, request: Request, circle_id: uuid.UUID) -> Response:
        me = circles.membership_of(cast(User, request.user), circle_id)
        note = services.add_note(me, **validated(CalendarNoteInSerializer, request))
        return Response(
            {"id": note.pk, "title": note.title, "note": note.note, "mine": True},
            status=status.HTTP_201_CREATED,
        )


class CalendarNoteDetailView(APIView):
    @extend_schema(tags=TAG, responses={204: None})
    def delete(self, request: Request, circle_id: uuid.UUID, pk: uuid.UUID) -> Response:
        services.remove_note(circles.membership_of(cast(User, request.user), circle_id), pk)
        return Response(status=status.HTTP_204_NO_CONTENT)
