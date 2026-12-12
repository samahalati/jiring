import uuid
from typing import cast

from drf_spectacular.utils import extend_schema
from rest_framework import serializers, status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import User
from apps.core.api import paginate, validated
from apps.notifications import services
from apps.notifications.models import Notification


class NotificationSerializer(serializers.ModelSerializer[Notification]):
    class Meta:
        model = Notification
        fields = ("id", "kind", "title", "body", "data", "read_at", "created_at")


class MarkReadSerializer(serializers.Serializer[None]):
    ids = serializers.ListField(child=serializers.UUIDField(), required=False)


def _user(request: Request) -> User:
    return cast(User, request.user)


class NotificationListView(APIView):
    @extend_schema(tags=["notifications"], responses=NotificationSerializer(many=True))
    def get(self, request: Request) -> Response:
        unread = request.query_params.get("unread") == "true"
        return paginate(
            request, services.for_user(_user(request), unread_only=unread), NotificationSerializer
        )


class UnreadCountView(APIView):
    @extend_schema(tags=["notifications"], responses={200: dict})
    def get(self, request: Request) -> Response:
        return Response({"count": services.for_user(_user(request), unread_only=True).count()})


class MarkReadView(APIView):
    @extend_schema(tags=["notifications"], request=MarkReadSerializer, responses={200: dict})
    def post(self, request: Request) -> Response:
        ids: list[uuid.UUID] | None = validated(MarkReadSerializer, request).get("ids")
        return Response(
            {"updated": services.mark_read(_user(request), ids)}, status=status.HTTP_200_OK
        )
