import uuid
from typing import cast

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.circles import selectors as circles
from apps.emrooz import selectors, weather

from .serializers import TodaySerializer, WeatherResponseSerializer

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
